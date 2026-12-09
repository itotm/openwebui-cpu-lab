# tools

| Script | Use |
| --- | --- |
| `check-patterns.py` | run before every commit: fails on private, public, tailnet and IPv6 addresses, MAC and e-mail addresses, keys, tokens, literal secret values and real home paths |

Install it as a pre-commit hook with:

```sh
printf '#!/bin/sh\nexec python3 tools/check-patterns.py\n' > .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
```
