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

## LocalStack ingestion and recovery

The cloud job provisioned the repository Terraform resources on LocalStack 4.12.0 and uploaded a synthetic finance-only document to S3. The worker received the S3 notification through SQS, rebuilt the real indexes, and encountered an intentionally missing publication bucket. The harness created that bucket and expedited the delivery lease on the isolated queue. The same message ID was redelivered. A fresh retriever loaded all three published artifacts from S3 and returned the new document for finance while excluding it for general staff. This verifies the worker-to-artifact path; an already-running API process loads its indexes at startup.

## Live answers and citations

The [default model run](https://github.com/NehaPrajwal1/vaultsearch/actions/runs/47171139917#summary-144484512140) used the actual API, Ollama, Gemma 3 4B and the application's ordinary time limits on a four-vCPU hosted runner. All four permitted questions returned synthesis unavailable. Answer coverage was 0/4 and citation precision was undefined because the system returned zero citations. An earlier run encountered a transient connection reset while starting Ollama. The workflow now retries startup readiness before attempting inference.

The [paired CPU study](https://github.com/NehaPrajwal1/vaultsearch/actions/runs/47172477374) repeated the four questions with the same user and API. The default 4B profile again produced zero drafts. Gemma 3 1B with a 150-second per-call timeout and 480-second request budget produced four drafts. Both model size and time budget changed, so their individual effects cannot be isolated. Only the experiment server received the extended budget.

| Staff question | Main fact in the 1B draft | Returned citations |
|---|---|---:|
| Onboarding buddy | Peer for the first month. The answer also appended an irrelevant staging acceptance criterion. | 0 |
| PTO allowance | 25 days per year plus public holidays | 0 |
| Annual offsite | Lisbon during the second week of September | 0 |
| Office network refresh | Replace all access points over two weekends | 0 |

The review compared the main facts against the permitted synthetic corpus. Four of four agreed on the central fact, three of four answered without the irrelevant addition, and zero of four included a citation. Citation coverage was 0%; citation precision has no denominator. Agreement with a known fact does not provide source attribution to the reader. Keep generated answers experimental. The four ordinary questions also provide no evidence about resistance to malicious input.

## Reproduce on GitHub

Use the Portfolio experiments workflow on Ubuntu with Python 3.12. Its six jobs cover keyword scaling, ranking, default answers, the smaller CPU generation profile, Docker and LocalStack. The workflow records the measured commit, runner CPU, timings, per-query rankings and returned answers in the run summary. Historical numbers above refer to their linked runs; fresh runners and model revisions can change measurements.
