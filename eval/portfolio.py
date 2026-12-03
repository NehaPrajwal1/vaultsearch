"""Run one portfolio experiment against the synthetic fixtures on a disposable runner."""
import argparse
import json
import os
import statistics
from pathlib import Path

from app.acl import IdentityStore, can_access
from app.retrieval_core import Retriever
from eval.evaluate import CASES, ndcg_at_10, percentile, reciprocal_rank


def keyword(identity):
    search = Retriever('indexes', identity, search_only=True)
    original = search.chunks
    for copies in (1, 8):
        search.chunks = [dict(chunk, chunk_id=f"{i}-{chunk['chunk_id']}", doc_id=f"{i}-{chunk['doc_id']}")
                         for i in range(copies) for chunk in original]
        timings = []
        for repetition in range(6):
            for question, _, user in CASES:
                result = search.search(user, question, mode='bm25', top_n=10)
                if repetition:
                    timings.append(result.stage_latency_ms['total'])
        print(f'{len(search.chunks)} chunks, {len(timings)} searches, '
              f'p50 {statistics.median(timings):.2f} ms, p95 {percentile(timings, .95):.2f} ms')


def ranking(identity):
    search = Retriever('indexes', identity)
    for mode in ('bm25', 'vector', 'hybrid', 'hybrid+rerank'):
        metrics = []
        search.search(CASES[0][2], CASES[0][0], mode=mode, top_n=10)
        for question, title, user in CASES:
            permitted = identity.expand_principals(user)
            relevant = {c['chunk_id'] for c in search.chunks if title.lower() in c['title'].lower()
                        and can_access(permitted, c['allowed_principals'])}
            result = search.search(user, question, mode=mode, top_n=10)
            assert all(can_access(permitted, c.allowed_principals) for c in result.chunks)
            ids = [c.chunk_id for c in result.chunks]
            row = ndcg_at_10(ids, relevant), reciprocal_rank(ids, relevant), result.stage_latency_ms['total']
            metrics.append(row)
            print(f'{mode} | {question} | labels={len(relevant)} | NDCG@10={row[0]:.4f}')
        ndcg, rr, latency = zip(*metrics)
        print(f'{mode}: NDCG@10 {statistics.mean(ndcg):.4f}, MRR@10 {statistics.mean(rr):.4f}, '
              f'p50 {statistics.median(latency):.2f} ms, p95 {percentile(latency, .95):.2f} ms')


def answers(identity, cpu_profile=False):
    from fastapi.testclient import TestClient
    from app.api import app
    import secrets

    os.environ.update(VAULTSEARCH_USER='user:ines', VAULTSEARCH_TOKEN=secrets.token_urlsafe(32),
                      VAULTSEARCH_SEARCH_ONLY='false')
    with TestClient(app) as client:
        if cpu_profile:
            from app.agents import Orchestrator
            from app.ollama_client import OllamaClient
            # Only the experimental test server gets the extended CPU time budget.
            app.state.live_factory = lambda: Orchestrator(app.state.retriever, identity,
                                                         OllamaClient(timeout=150, budget=480))
        for question, title, user in CASES:
            if user != 'user:ines':
                continue
            response = client.post('/api/ask', json={'question': question}, headers={
                'Authorization': 'Bearer ' + os.environ['VAULTSEARCH_TOKEN']})
            response.raise_for_status()
            result = response.json()
            sources = [item for item in result['evidence'] if item['doc_id'] in result['citations']]
            print(json.dumps(dict(question=question, expected_title=title, answer=result['answer'],
                                  citations=result['citations'], cited_sources=sources,
                                  status=result['trace'].get('answer_status'),
                                  fallback=result['trace'].get('synthesis_fallback')), ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('experiment', choices=['keyword', 'ranking', 'answers', 'answers-cpu'])
    args = parser.parse_args()
    identity = IdentityStore.load(Path('data/users_groups.json'))
    {'keyword': keyword, 'ranking': ranking, 'answers': answers,
     'answers-cpu': lambda store: answers(store, cpu_profile=True)}[args.experiment](identity)
