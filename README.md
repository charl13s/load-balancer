# Distributed Load Balancer

**ICS 4104: Distributed Systems — Assignment 1**

A load balancer that routes asynchronous HTTP requests across a dynamically-sized pool of replicated web servers using consistent hashing, all containerized on a single Docker network. The system self-heals: dead servers are detected and respawned automatically.

Repository: <https://github.com/charl13s/load-balancer>

**Video demo:** [https://drive.google.com/…]  *(add link before submission)*

---

## Table of contents

1. [Overview](#1-overview)
2. [System architecture](#2-system-architecture)
3. [Repository structure](#3-repository-structure)
4. [Prerequisites and dependencies](#4-prerequisites-and-dependencies)
5. [Installation](#5-installation)
6. [Running the system](#6-running-the-system)
7. [API reference](#7-api-reference)
8. [Testing](#8-testing)
9. [Design choices](#9-design-choices)
10. [Assumptions](#10-assumptions)
11. [Performance analysis (Task 4)](#11-performance-analysis-task-4)
12. [Contributions](#12-contributions)
13. [References](#13-references)

---

## 1. Overview

A load balancer is a piece of infrastructure that distributes incoming client requests across multiple backend server instances so no single server becomes a bottleneck. In production, load balancers underpin distributed caches, sharded databases, and any horizontally-scaled web service.

This project implements a load balancer that:

- Manages **N replicated web servers** dynamically (add, remove, respawn on failure).
- Routes each client request to a chosen server using a **consistent hashing** algorithm — the same request always lands on the same server, and adding or removing a server only re-distributes a small fraction of traffic.
- Runs entirely inside Docker containers on a shared network, with the load balancer itself being a container that spawns and kills sibling containers via the host's Docker socket.
- Detects dead servers via periodic HTTP heartbeats and spawns replacements automatically.
- Exposes a REST API for clients (`/<path>`) and operators (`/rep`, `/add`, `/rm`).

The implementation follows the four-task breakdown in the assignment PDF: minimal web server (Task 1), consistent hashing data structure (Task 2), load balancer container (Task 3), and empirical analysis (Task 4).

---

## 2. System architecture

```
                           +---------------------------+
   Client 1  --\           |   Docker network: net1    |
   Client 2  ---\          |                           |
   Client 3  ----> port    |   +--------------------+  |
     ...          5000 --> |   |  Load Balancer     |  |
   Client N  ---/          |   |  (Flask + docker   |  |
                           |   |   SDK + heartbeat) |  |
                           |   +---------+----------+  |
                           |             | routes to   |
                           |             v             |
                           |   +--------+  +--------+  |
                           |   |Server-1|  |Server-2|  |...
                           |   +--------+  +--------+  |
                           +---------------------------+
```

**Request flow:**
1. Client sends `GET /home` to the load balancer at `localhost:5000`.
2. LB generates a 6-digit request ID, hashes it (`H(id) mod 512`), looks up the clockwise-nearest occupied slot in a 512-slot ring to pick a server.
3. LB proxies the request over the internal Docker network to `http://<chosen-server>:5000/home`.
4. Chosen server returns `{"message": "Hello from Server: <ID>", "status": "successful"}`.
5. LB forwards that response back to the client.

**Failure detection:**
A daemon thread inside the LB polls each managed server's `/heartbeat` endpoint every 5 seconds. If any server fails to respond within the timeout, the LB removes it from the ring, kills its container (idempotent cleanup), spawns a fresh replacement container on the same Docker network, and adds the new server_id to the ring.

**Consistent hashing:**
Each physical server is placed in the ring K=9 times (virtual servers) via `Φ(i, j) mod 512`. Requests hash via `H(request_id) mod 512` and route clockwise to the nearest virtual server. Slot collisions during virtual placement are resolved with linear probing.

---

## 3. Repository structure

```
distributed-lb/
├── server/                        # Task 1: minimal Flask web server
│   ├── server.py                  #   /home, /heartbeat
│   ├── Dockerfile                 #   built as lb-server:latest
│   └── requirements.txt
├── hashing/                       # Task 2: consistent hash data structure
│   ├── consistent_hash.py         #   spec hash functions (v1)
│   ├── consistent_hash_v2.py      #   redesigned hash functions (Task 4 A-4)
│   ├── test_consistent_hash.py    #   pytest unit tests
│   └── requirements.txt
├── loadbalancer/                  # Task 3: load balancer container
│   ├── app.py                     #   Flask routes + heartbeat thread
│   ├── consistent_hash.py         #   copy of hashing module for image build
│   ├── consistent_hash_v2.py      #   copy of v2 module for image build
│   ├── docker_manager.py          #   spawn/kill/list containers via Docker SDK
│   ├── stub_lb.py                 #   standalone stub used during development
│   ├── test_docker_manager.py     #   manual integration test
│   ├── test_heartbeat.py          #   heartbeat behaviour test
│   ├── _mocks/                    #   mock modules for USE_MOCKS=1 dev mode
│   ├── Dockerfile                 #   built as lb-loadbalancer:latest
│   ├── .dockerignore
│   └── requirements.txt
├── analysis/                      # Task 4: async load tester + experiments
│   ├── load_test.py               #   aiohttp async client
│   ├── plots.py                   #   matplotlib chart generation
│   ├── run_experiments.py         #   A-1 through A-4 orchestrator
│   ├── requirements.txt
│   └── results/                   #   generated CSVs, PNGs, JSON summaries
├── docker-compose.yml             # orchestrates the LB service + external net1
├── Makefile                       # one-command lifecycle: up, down, analysis
├── .gitignore
└── README.md                      # this file
```

---

## 4. Prerequisites and dependencies

### System

| Requirement          | Minimum version | Notes |
|---------------------|-----------------|-------|
| Ubuntu (or Linux)   | 20.04           | Anywhere Docker runs |
| Docker Engine       | 20.10           | Installed via Docker's official APT repo, not `snap install docker` |
| Docker Compose      | v2              | Bundled with Docker Engine 20.10+ |
| Python              | 3.10            | For running tests and experiments on the host |
| make                | any             | Ships with Ubuntu build-essential |

### Python libraries

Installed automatically per component. Not needed on the host except for tests and experiments.

| Component        | Libraries |
|------------------|-----------|
| `server/`        | `flask` |
| `loadbalancer/`  | `flask`, `docker`, `requests` |
| `hashing/`       | `pytest` (tests only) |
| `analysis/`      | `aiohttp`, `matplotlib`, `pandas` |

---

## 5. Installation

```bash
# 1. Clone the repository
git clone https://github.com/charl13s/load-balancer.git
cd load-balancer

# 2. (Optional) Create a Python virtualenv on the host — needed for tests
#    and analysis experiments. NOT needed just to run the load balancer.
python3 -m venv .venv
source .venv/bin/activate
pip install -r loadbalancer/requirements.txt
pip install -r hashing/requirements.txt
pip install -r analysis/requirements.txt

# 3. Confirm Docker works without sudo (add yourself to the docker group if not)
docker ps
```

If `docker ps` fails with a permissions error:

```bash
sudo usermod -aG docker $USER
newgrp docker
```

That's the entire installation. Everything else is automated by the Makefile.

---

## 6. Running the system

The Makefile handles the whole lifecycle.

```bash
make            # show all available targets
make up         # build images, create network, start the LB stack
make down       # stop LB and clean up all managed server containers
make logs       # follow LB logs
make clean      # nuke everything (images, network, results)
```

### First run (from a clean clone)

```bash
make up
```

Approximate output:

```
docker build -t lb-server:latest ./server
docker build -t lb-loadbalancer:latest ./loadbalancer
docker compose up -d

Current state:
NAME   IMAGE                    COMMAND           STATUS         PORTS
lb     lb-loadbalancer:latest   "python app.py"   Up 6 seconds   0.0.0.0:5000->5000/tcp

Managed servers:
NAMES      STATUS
Server-3   Up 4 seconds
Server-2   Up 4 seconds
Server-1   Up 5 seconds

LB URL: http://localhost:5000
```

The LB now listens at `http://localhost:5000`.

### Verify it works

```bash
curl http://localhost:5000/rep
curl http://localhost:5000/home
```

Expected:

```json
{"message": {"N": 3, "replicas": ["Server-1", "Server-2", "Server-3"]}, "status": "successful"}
{"message": "Hello from Server: 1", "status": "successful"}
```

### Configurable environment variables

Override at `make up` time:

| Variable            | Default | Purpose |
|---------------------|---------|---------|
| `DEFAULT_N`         | 3       | Number of servers to bootstrap |
| `SLOTS`             | 512     | Total slots in the consistent hash ring |
| `VIRTUALS`          | 9       | Virtual server replicas per physical server |
| `HEARTBEAT_INTERVAL`| 5       | Seconds between heartbeat polls |
| `HEARTBEAT_TIMEOUT` | 2       | Per-server heartbeat request timeout |
| `STARTUP_GRACE`     | 3       | Seconds to wait after bootstrap before starting heartbeat |
| `HASH_VERSION`      | v1      | `v1` = spec hash functions; `v2` = redesigned (Task 4 A-4) |
| `USE_MOCKS`         | (unset) | Set to `1` to run the LB with in-memory mocks for local dev |

Example — start with 5 servers using the v2 hash:

```bash
DEFAULT_N=5 HASH_VERSION=v2 make up
```

### Shutdown

```bash
make down
```

Stops the LB via docker compose, then removes all containers tagged `lb-managed=true` (necessary because the LB spawns them outside compose's control).

---

## 7. API reference

All endpoints are exposed on `http://localhost:5000`.

### `GET /rep`
List current replicas.

```json
{"message": {"N": 3, "replicas": ["Server-1", "Server-2", "Server-3"]}, "status": "successful"}
```

### `POST /add`
Spawn new server replicas.

Payload:
```json
{"n": 4, "hostnames": ["S5", "S4", "S10", "S11"]}
```

- `n` is the number of servers to add.
- `hostnames` is a list of preferred names (`len(hostnames) <= n`). Auto-generated random names fill the remainder.

Response (success): shape identical to `/rep` after the addition. HTTP 200.
Response (invalid): `{"message": "<Error> Length of hostname list is more than newly added instances", "status": "failure"}`, HTTP 400.

### `DELETE /rm`
Remove server replicas.

Payload:
```json
{"n": 2, "hostnames": ["S5"]}
```

- `n` is the number of servers to remove.
- `hostnames` are the preferred victims. Any remaining removals are chosen at random.

Response shapes mirror `/add`.

### `GET /<path>`
Route a client request. The load balancer picks a server via consistent hashing and proxies the GET to that server. Only `/home` is a registered path on the managed servers.

- `GET /home` → JSON from the chosen server (`Hello from Server: <ID>`).
- `GET /anything_else` → HTTP 400 `<Error> '/anything_else' endpoint does not exist in server replicas`.

---

## 8. Testing

Three layers of tests are provided.

### 8.1 Unit tests — hashing module

Pytest tests covering ring initialization, add/remove semantics, deterministic lookup, distribution sanity, and probing under forced collisions.

```bash
cd hashing
pytest -v
```

Or via the Makefile:

```bash
make test
```

All 6 tests should pass.

### 8.2 Integration test — Docker manager

Manual script that verifies the Docker SDK integration end-to-end. Requires the server image to be built (`make build-server`) and the `net1` network to exist.

```bash
cd loadbalancer
python test_docker_manager.py
```

Expected: `spawn_server: OK`, `list_servers: OK -> ['dm-test-s1', 'dm-test-s2']`, `kill_server: OK`, `idempotent kill: OK`, `ALL TESTS PASSED`.

### 8.3 End-to-end test — heartbeat replacement

Manual script that runs the heartbeat loop against the mock docker_manager, simulates a server death via `_set_alive(False)`, and confirms the LB spawns a replacement.

```bash
cd loadbalancer
python test_heartbeat.py
```

Expected output ends with `PASS: dead server was replaced with a fresh one`.

### 8.4 Full experiments (Task 4)

See section 11.

---

## 9. Design choices

### Consistent hashing over a 512-slot ring

Each request hashes to a slot; each server occupies K=9 virtual slots. Clockwise lookup finds the responsible server. This gives O(1) placement and O(M) worst-case lookup (M=512, effectively constant). Slot collisions during virtual placement are resolved with **linear probing** — simpler than quadratic and adequate given K/M = 27/512 = 5% density.

### Poll-based heartbeat over Docker events

Docker events fire on container-level failures (`docker stop`, OOM) but not on application-level ones (deadlocked Flask). A real HTTP heartbeat catches both. Overhead is negligible (N HTTP calls every 5s).

### New server IDs on respawn, not ID reuse

When `Server-2` (id=2) dies and gets replaced, the new container gets id=4 (next available), not id=2. Reasoning: reusing IDs makes the ring's behaviour history-dependent in confusing ways. With monotonic IDs, "which server handles request R?" depends only on the current set of servers.

### Privileged container with mounted Docker socket

The LB spawns and kills sibling containers by talking to the host's Docker daemon via `/var/run/docker.sock`. This requires (a) mounting the socket into the container and (b) running the container as `--privileged`. The Docker SDK is used instead of `os.popen("docker run …")` for cleaner error handling and no shell-escape concerns.

### USE_MOCKS environment switch for local iteration

Setting `USE_MOCKS=1` swaps the real hashing and Docker manager for in-memory mocks. This lets the LB run without any Docker infrastructure — useful for iterating on route logic and for the async client's development. Same code path; only two imports change.

### HASH_VERSION environment switch

`v1` uses the assignment's specified hash functions. `v2` uses redesigned ones with better distribution properties. The switch enables the A-4 experiment to run both versions without editing source code.

### Snapshot-then-mutate concurrency pattern

The heartbeat holds `state_lock` only during snapshotting and mutation, never during HTTP calls. This keeps `/add` and `/rm` responsive even when servers are slow. Same pattern is used in the request-routing path.

### Startup grace period

At bootstrap, the LB waits `STARTUP_GRACE` seconds (default 3) after spawning the initial containers before starting the heartbeat thread. Without this pause, the first heartbeat cycle can see a container as "dead" purely because Flask inside hasn't finished binding to port 5000 yet.

---

## 10. Assumptions

- **Hostname format:** The assignment PDF uses examples like `Server 1` (with a space). Docker container names cannot contain spaces (`[a-zA-Z0-9][a-zA-Z0-9_.-]*`). We use `Server-1` (with a hyphen) instead.
- **Request IDs:** Generated by the load balancer per the spec ("assume 6-digit random"). Not derived from the client's identity or from the request payload.
- **Only `/home` is a valid proxied path.** Task 1 only defines that endpoint on the servers. Any other path returns HTTP 400 without contacting a server.
- **`/rm` with `n` greater than current replica count is silently capped**, not treated as an error. The spec does not define this case.
- **`/rm` with duplicate hostnames** silently skips duplicates.
- **`net1` is an external Docker network** managed by the Makefile, not by docker-compose. This is because the LB spawns real containers on it that compose does not know about; letting compose own the network would cause `docker compose down` to fail on the still-attached siblings.
- **Server containers are stateless.** They know only their own `SERVER_ID`. Killing one loses no data.
- **The system runs on a single Docker host.** Multi-host operation would require an overlay network and is out of scope.

---

## 11. Performance analysis (Task 4)

All experiments use **10,000 asynchronous requests** per run at concurrency 200. Reproducible via:

```bash
make up
make analysis-a1        # A-1 alone
make analysis-a2        # A-2 alone
make analysis-a3        # A-3 alone
make analysis-a4        # A-4 alone (restarts LB with HASH_VERSION=v2 automatically)
make analysis           # all four in sequence
```

Raw CSVs, JSON summaries, and PNG charts are written to `analysis/results/`.

### 11.1 A-1 — Distribution with N=3 (v1 hash)

10,000 requests to `/home` with 3 servers. Bar chart of request count per server.

![A-1 bar chart](analysis/results/a1_bar_chart.png)

| Server | Requests | Share |
|--------|---------:|------:|
| Server 1 | 8,475 | 84.8% |
| Server 3 | 1,059 | 10.6% |
| Server 2 |   466 |  4.7% |

**Observation.** One server handled roughly 18× the traffic of another. This is the direct consequence of the assignment's hash function `Φ(i, j) = i² + j² + 2j + 25`: for small values of `i` and `j`, all 27 virtual server slots cluster in the range 26 to 130. The remaining ~380 slots wrap clockwise and land on whoever owns the first occupied slot after the empty region — heavily favoring one server.

This is a real limitation of the spec hash, not a bug in the implementation. A-4 demonstrates the improvement from redesigned hash functions.

### 11.2 A-2 — Scaling behaviour (v1 hash, N = 2 to 6)

For each N from 2 to 6, run 10,000 requests. Line chart of average load per server.

![A-2 line chart](analysis/results/a2_line_chart.png)

| N | Average per server | Dominant server | Dominant's share |
|--:|-------------------:|-----------------|------------------:|
| 2 | 5,000              | Server 2        | 87.5% |
| 3 | 3,333              | Server 2        | 82.4% |
| 4 | 2,500              | Server 2        | 80.2% |
| 5 | 2,000              | Server 2        | 78.0% |
| 6 | 1,667              | Server 2        | 71.9% |

**Observation.** The mean load per server drops as expected (average = 10,000/N — a mathematical inevitability). But the *distribution* stays broken. The dominant server continues to handle roughly 4-7× more traffic than the others, regardless of how many additional servers are added.

**This is the key insight of the experiment:** with the spec's hash function, horizontally scaling out does not fix load imbalance. It merely adds mostly-idle capacity. A load balancer whose distribution collapses onto one server defeats the purpose of load balancing.

Per-N distribution charts (`a2_bar_n2.png` through `a2_bar_n6.png`) confirm the same skew at each N.

### 11.3 A-3 — Failure and recovery

Fire 10,000 async requests; kill one server via `docker stop` at T=5s; measure the time until the LB spawns a replacement and requests continue succeeding.

![A-3 timeline](analysis/results/a3_timeline.png)

| Metric | Value |
|--------|------:|
| Kill event | T=5.0s |
| Recovery observed (new `/rep`) | T=17.0s |
| Recovery duration | **11.98s** |
| Total requests | 10,000 |
| Failed requests during outage | 12 (0.12%) |

**Observation.** Recovery time decomposes roughly as:

- **≤5 s** — worst-case wait for the next heartbeat cycle to notice the death (heartbeat interval is 5s).
- **~1 s** — `docker run` for the replacement container.
- **~5 s** — new Flask process binding to port 5000 inside the fresh container.
- **≤0.5 s** — polling latency of the recovery observer.

**Trade-off worth naming.** Recovery could be halved by shortening `HEARTBEAT_INTERVAL` to 2s, at the cost of doubled network chatter and more false positives from transient slowness. Faster detection also requires a stricter timeout, which risks flapping under load. The default of 5s is a reasonable compromise.

Only 12 requests failed during the 12-second outage window — the LB's routing logic gracefully handles the case where the chosen server has become unreachable (`requests.RequestException` → HTTP 502 to the client). No requests were lost after the replacement came online.

### 11.4 A-4 — Modified hash functions

We designed alternative hash functions to fix the clustering problem observed in A-1 and A-2.

**Design.** Use large multipliers coprime to M=512 (any odd number, since 512 = 2⁹) so multiplication becomes a permutation modulo 512:

- `H(i) = (i × 2654435761 + 0xA5A5A5A5)` — Fibonacci-style multiplier with a shift so small `i` values don't map to small outputs.
- `Φ(i, j) = (i × 2246822519) XOR (j × 2654435761)` — two independently-scaled inputs XOR-mixed so nothing clusters.

All results taken mod 512. The class API is unchanged; only the two hash functions differ.

Rerun of A-1 and A-2 with the new functions:

![A-4 N=3 bar chart](analysis/results/a4_results/a4_bar_chart.png)

![A-4 line chart](analysis/results/a4_results/a4_line_chart.png)

Comparison of the worst-case skew (dominant server share divided by weakest server share) at each N:

| N | v1 skew (spec) | v2 skew (redesigned) | Improvement |
|--:|---------------:|---------------------:|:-----------:|
| 2 |  7.0×          | 1.36×                | 5.1× better |
| 3 | 17.6×          | 1.28×                | 13.7× better |
| 4 | 20.6×          | 3.4×                 | 6.1× better |
| 5 | 20.4×          | 2.0×                 | 10.2× better |
| 6 | 44.9×          | 1.8×                 | 24.9× better |

**Observation.** The redesigned hash improves distribution dramatically — at N=3 the worst-case skew drops from 18× to 1.28×, and at N=6 from 45× to 1.8×.

Notice that v2 gets **better** as N grows: with more virtual servers, the ring becomes denser and the clockwise wrap-around covers smaller arcs. This is the signature of a functioning consistent hash.

**Why v2 is still imperfect at low N.** With K=9 virtual servers per physical server, N=3 gives only 27 occupied slots out of 512 (5.3% density). Even with a well-distributed hash, that leaves 95% of slots empty, forcing many requests to wrap around to whichever server happens to own the first occupied slot past a gap. Empirically, K ≈ 50 would achieve near-uniform distribution — but the assignment specifies K = log₂(M) = 9. This is a documented weakness of small-K consistent hashing that the spec's K = log₂(M) rule does not fully solve.

### 11.5 Summary of findings

1. The spec's hash functions cluster virtual servers into a small arc of the ring, producing extreme load skew that scaling out does not fix.
2. Redesigned hash functions eliminate the disaster case; residual imbalance is a function of K, not the hash quality.
3. Failure recovery works reliably (0.12% request loss during a 12s outage) and is bounded by the heartbeat interval plus container startup time.
4. Horizontal scaling only benefits the *average* load; distribution *quality* depends entirely on the hash function.

---

## 12. Contributions

Individual contributions are also reflected in the commit history at <https://github.com/charl13s/load-balancer/graphs/contributors>.

| Member | Responsibilities |
|--------|------------------|
| **[Name 1] (charl13s)** — Lead / Integrator | Load balancer Flask app (`app.py`), heartbeat monitor, docker-compose orchestration, Makefile, load balancer container, hash version switching, integration testing, this README |
| **[Name 2] (ED)** — Consistent hashing | `hashing/consistent_hash.py`, pytest unit tests, linear-probing collision handling, design write-up in section 9 |
| **[Name 3] (SK)** — Server + Docker manager | `server/server.py` and its Dockerfile, `loadbalancer/docker_manager.py` using the Docker Python SDK, container-lifecycle idempotency, `test_docker_manager.py` |
| **[Name 4] (partD)** — Analysis | `analysis/load_test.py` async client, `analysis/plots.py` chart generation, `analysis/run_experiments.py` orchestration for A-1 through A-4 |

---

## 13. References

- Assignment brief: *ICS 4104 Distributed Systems — Assignment 1: Implementing a Customizable Load Balancer*.
- Reference implementation cited by the assignment: <https://github.com/prasenjit52282/shardQ>.
- Roughgarden, T. and Valiant, G. "CS168: Lecture 1 — Introduction and Consistent Hashing." Stanford, 2022.
- Li, J., Nie, Y., Zhou, S. "A dynamic load balancing algorithm based on consistent hash." *IMCEC 2018*.
- Docker documentation: <https://docs.docker.com/>.
