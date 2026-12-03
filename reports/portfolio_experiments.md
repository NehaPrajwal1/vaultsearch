# Portfolio experiments

[GitHub Actions measurements and raw outputs](https://github.com/NehaPrajwal1/vaultsearch/actions/runs/47170473906) · [Measured source](https://github.com/NehaPrajwal1/vaultsearch/tree/8c7f21fc4b93bcb95f36b0ca16ca81ed5c258899)

## Keyword latency

Twelve fixed question/persona pairs ran once for warm-up and five more times for measurement per size. Times cover permission filtering and in-process retrieval. The larger fixture repeats the synthetic corpus eight times with unique IDs and the same access mix. The runner used Ubuntu 24.04, Python 3.12.16 and four Intel Xeon 6975P-C virtual CPUs.

| Chunks | Timed searches | Median | p95 |
|---:|---:|---:|---:|
| 513 | 60 | 8.60 ms | 12.24 ms |
| 4,104 | 60 | 69.72 ms | 101.99 ms |

An eightfold increase in chunks took about eight times as long at the median. The current implementation rebuilds BM25 over permitted text for each query. These figures cover one serial workload on a shared runner.

## Retrieval quality

All four modes used the same 12 synthetic questions, authorized personas and top-ten cutoff. Relevance labels use a title substring within the permitted corpus. Each mode received one warm-up search and then one timed search per question on a four-vCPU AMD EPYC 9V74 runner. Each returned chunk passed the permission check.

| Mode | NDCG@10 | MRR@10 | Median | p95 |
|---|---:|---:|---:|---:|
| BM25 | 0.7848 | 0.7083 | 9.36 ms | 13.27 ms |
| Vector | 0.8533 | 0.7917 | 9.50 ms | 10.18 ms |
| Hybrid | 0.8440 | 0.7500 | 19.36 ms | 24.32 ms |
| Hybrid with reranking | 0.8652 | 0.7917 | 747.01 ms | 827.07 ms |

Reranking improved NDCG@10 on the payments outage question from 0.6214 to 0.7975. It reduced the vendor remediation score from 0.9266 to 0.8611. Vector retrieval matched the reranked system on mean reciprocal rank with substantially lower latency on this fixture. Twelve title-labeled questions give limited evidence about performance on new questions.

## Docker startup

A clean build of the search target served the UI and authenticated keyword API. The smoke check verified six returned excerpts, rejection of missing credentials and conflicting identities, absence of the finance budget in the staff response, disabled generation, and search recovery. The runner removed the test container and image after the check.
