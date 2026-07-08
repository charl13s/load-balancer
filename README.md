# Load Balancer Project

> **Note**: This README is currently incomplete because Charles has not yet completed the integration of `app.py`, created the `docker-compose.yml`, or the `Makefile`. Only the "Performance Analysis" and "Individual Contributions (Person D)" sections are populated below.

## Performance Analysis

This section contains the performance analysis and request distribution charts produced by the asynchronous load tester (`analysis/load_test.py` and `analysis/run_experiments.py`).

### Experiment A-1: Request Distribution (N=3)
In this experiment, 10,000 requests were sent asynchronously to the `/home` endpoint with exactly 3 server instances in the cluster.
![A-1 Bar Chart](analysis/results/a1_bar_chart.png)

**Observation:** With the current setup, we observe the request distribution among the servers. 
**Analysis:** If the load balancer operates in a perfect round-robin or if the consistent hashing function evenly distributes the 10,000 random request IDs, the load across servers should be relatively equal (around 33% each).

### Experiment A-2: Scalability (N=2 to N=6)
In this experiment, the load balancer was scaled from 2 servers to 6 servers, with 10,000 requests sent at each scaling level. 
![A-2 Line Chart](analysis/results/a2_line_chart.png)

**Observation:** As the number of servers `N` increases, the average load per server decreases inversely.
**Analysis:** The average number of requests processed by each server gracefully declines, demonstrating the horizontal scalability of the load balancer. The consistent hashing ensures minimal reshuffling of request-to-server mappings.

### Experiment A-3: Server Failure and Recovery
*(Incomplete - Requires Real Docker Integration)*

**Note:** This experiment requires the load balancer's heartbeat monitor to detect a stopped Docker container and automatically spawn a replacement. Because the real load balancer has not been wired up with `docker_manager.py` (Charles's task is incomplete), this experiment cannot currently be performed meaningfully.

### Experiment A-4: Modified Hash Functions
In this experiment, the original hash functions `H(i)` and `Phi(i, j)` in `consistent_hash.py` were modified.
* `H(i)` was changed to: `i^3 + i + 17`
* `Phi(i, j)` was changed to: `(i^2 + j^2 + 2j + 25) ^ 0x5A`

We then re-ran the 10,000 requests against `N=3` and scaled from `N=2` to `N=6`.
![A-4 Bar Chart](analysis/results/a4_results/a4_bar_chart.png)
![A-4 Line Chart](analysis/results/a4_results/a4_line_chart.png)

**Observation:** With the modified hash functions, the distribution characteristics among the virtual servers shift.
**Analysis:** Depending on the modified polynomial and bitwise behavior of the newly chosen hashes, the distribution of slots around the hash ring varies. A well-distributed hash function ensures fewer collisions and a balanced load.

## Individual Contributions
* **Person D:** Implemented the asynchronous load-testing client in `load_test.py` utilizing `aiohttp` to send 10,000 concurrent requests without file-descriptor exhaustion. Created the `plots.py` module to generate matplotlib visualizations. Wrote the experiment orchestration script `run_experiments.py` to coordinate the load balancer API calls (`/add`, `/rm`, `/rep`) and sequentially run the 4 required experiments. Wrote the Performance Analysis section of the README. Modified hash functions for Experiment A-4.
