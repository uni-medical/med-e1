# ae-holder: the container that holds a cluster user's network namespace for a run (ae/cluster.py). It does nothing
# but stay; the user's sessions run on the host, in boxes that share this container's network.
FROM alpine:3.20
LABEL org.auto-evolving.image=ae-holder
CMD ["sh", "-c", "trap 'exit 0' TERM INT; while :; do sleep 3600 & wait $!; done"]
