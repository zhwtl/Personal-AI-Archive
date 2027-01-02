# Third-party material used by the JCS PoC

The files under `reference/input/`, `reference/output/`, and `reference/outhex/`
are six public reference vectors whose content was taken from the Apache-2.0
licensed `trailofbits/rfc8785.py` repository, tag `v0.1.4`, commit
`4d9b161f6054301d98d0566e813d020fb019ee10`. For repository whitespace checks,
the text-only input, outhex, and license files use LF instead of the upstream
checkout's CRLF. The canonical output files remain byte-for-byte identical.

The upstream test README states that its pre-computed inputs and known answers
come from the Apache-2.0 licensed `cyberphone/json-canonicalization` reference
implementation. The upstream Apache License 2.0 text is included as
`reference/LICENSE-APACHE-2.0.txt`.

Sources checked on 2027-01-02:

- <https://github.com/trailofbits/rfc8785.py/tree/v0.1.4/test/assets>
- <https://github.com/cyberphone/json-canonicalization>

The numeric vectors in `run_poc.py` are the public IEEE-754 hexadecimal cases
published in the `rfc8785.py` v0.1.4 test suite and cross-checked against RFC
8785 section 3.2.2.3. Other synthetic and deterministic generated cases in the
script were written for this PAI PoC.
