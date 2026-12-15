"""Clairic clients.

- `clients`: `Clairic` and `AsyncClairic`.
- `images`: reading and encoding inline images.
- `request`: credentials, endpoint, headers and body of a request.
- `response`: parsing a response into a `Result`, or into the error it reports.
"""

from clairic._client.clients import AsyncClairic, Clairic

__all__ = ["AsyncClairic", "Clairic"]
