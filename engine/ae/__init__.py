"""The auto-evolving engine: processes, runs, steps, and the cluster the sessions of a run work in.

    process.py   a process: its directories, configs.json, tasks, static plugins, the blob store; init_process
    rawres.py    raw resources: index.json, the requests a proposer makes of a person, what plugins declare
    models.py    the sessions' models: <provider>/<model>[,<effort>] and the endpoint that serves it
    run.py       run_process: evolve steps, compares, the run's two records, breakpoints
    step.py      one step on the cluster: the tasks, then (evolve) the proposer and the gate on its commit
    cluster.py   a run's cluster: the users' network namespaces, the sessions' boxes, the service containers
    gate.py      what the engine requires of a proposer's commit before it becomes the next checkpoint
    digest.py    the facts a proposer reads: a step's digest, the history of the evolve steps

What runs inside the cluster (the sessions' boxes, the service containers) is runtime/, bound there at /opt/ae.
"""
