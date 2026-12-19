# exactly-once-sandbox

A small sandbox for the article [The row is not the decision: exactly-once publishing in a one-person newsroom](https://dev.to/olegkukharenko/the-row-is-not-the-decision-exactly-once-publishing-in-a-one-person-newsroom-70b).

It reproduces the publishing core of that system in about 100 lines of Python. It uses SQLite from the standard library and synthetic data, with no network and no dependencies. The production code is private. This sandbox is just the mechanism.

## The mechanism

1. **Claim.** An `UPDATE … WHERE state = 'approved'` moves the draft to `publishing`. In the same transaction, the publisher's choice of channels is written to a snapshot that never changes.
2. **Send.** The decision goes on the bus under a message ID derived from the decision ID, so the bus drops a repeat.
3. **Mark.** The draft becomes `published`. A crash before this step leaves it in `publishing`, and a retry continues from there.

## Run it

```bash
python3 example.py              # the example from the article
python3 publish.py              # two crash scenarios, safeguards on
python3 publish.py --no-dedupe  # the bus keeps the repeat: a double post
python3 publish.py --no-snapshot  # the late retry's channels win: the bug a review found
python3 -m unittest -v          # safeguards hold; each switch breaks exactly one thing
```

The two scenarios:

- **late-retry**: the process dies after the claim. A late request arrives with a different choice of channels. Only the snapshot keeps what the publisher decided.
- **redelivery**: the process dies after sending and before marking. The retry sends the same decision again. Only the stable message ID keeps it to one post.

Try changing it yourself: break a safeguard in a way the switches don't cover, then add a test that catches it.

## License

Apache-2.0
