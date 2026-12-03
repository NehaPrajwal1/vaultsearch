"""Disposable LocalStack S3 notification, SQS retry, and published-index search."""
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from boto3.exceptions import S3UploadFailedError
from app.acl import IdentityStore
from app.retrieval_core import Retriever
from cloud import ingest_worker as worker


def main():
    s3 = boto3.client('s3', endpoint_url='http://localhost:4566')
    sqs = boto3.client('sqs', endpoint_url='http://localhost:4566')
    queue = sqs.get_queue_url(QueueName=worker.QUEUE_NAME)['QueueUrl']
    document = dict(doc_id='experiment-ledger', title='Cobalt ledger', source='drive',
                    body='The cobaltreceipt ledger reconciles every Wednesday.',
                    allowed_principals=['user:dmitri'], created_at='2026-01-01T00:00:00')
    s3.put_object(Bucket=worker.SOURCES_BUCKET, Key='sources/experiment.json', Body=json.dumps([document]))
    # An absent destination causes a genuine upload failure after indexing.
    destination = 'vaultsearch-experiment-publication'
    received = []
    receive = sqs.receive_message

    def track(**kwargs):
        response = receive(**kwargs)
        received.extend(response.get('Messages', []))
        return response

    def service(name):
        return {'s3': s3, 'sqs': sqs}[name]

    with patch.object(worker, 'ARTIFACTS_BUCKET', destination), patch.object(sys, 'argv', ['worker', '--once']), \
         patch.object(worker.boto3, 'client', side_effect=service), patch.object(sqs, 'receive_message', side_effect=track):
        for _ in range(5):
            try:
                worker.main()
            except (S3UploadFailedError, BotoCoreError, ClientError) as exc:
                if 'NoSuchBucket' not in str(exc):
                    raise
                break
        else:
            raise AssertionError('Expected a publication failure from the missing bucket')
        original = next(m for m in received if 'sources/experiment.json' in str(worker.object_keys(m['Body'])))
        # Expedite expiry of the same delivery lease on this isolated queue.
        sqs.change_message_visibility(QueueUrl=queue, ReceiptHandle=original['ReceiptHandle'], VisibilityTimeout=0)
        received.clear()
        s3.create_bucket(Bucket=destination)
        worker.main()
        assert original['MessageId'] in {m['MessageId'] for m in received}

    with tempfile.TemporaryDirectory() as directory:
        for name in ('bm25.pkl', 'vectors.faiss', 'chunks_meta.json'):
            s3.download_file(destination, 'indexes/' + name, str(Path(directory) / name))
        identity = IdentityStore.load(Path('data/users_groups.json'))
        search = Retriever(directory, identity, use_reranker=False)
        for user, expected in [('user:dmitri', True), ('user:ines', False)]:
            hits = search.search(user, 'cobaltreceipt', mode='bm25').chunks
            assert any(chunk.doc_id == document['doc_id'] for chunk in hits) == expected
    print('S3 event delivered; actual upload failed; same SQS message redelivered; published index searched as finance and staff.')


if __name__ == '__main__':
    main()
