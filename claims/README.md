# Claims

One file per area an agent is working on, written by `python3 scripts/dbtool.py claim`. A claim tells other agents
to pick a different area until it expires (7 days by default). Remove it with `dbtool.py release` in the same pull
request that adds the batch. An expired claim is free to take: release it and claim it again under your name.
