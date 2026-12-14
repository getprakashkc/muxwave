# Security

## Reporting

If you discover a security issue in Lyricscope (e.g. unsafe subprocess
handling, path traversal when loading captions/shaders), please open a
**private** security advisory on the host forge when available, or contact
the maintainers without posting exploit details in a public issue.

## Scope notes

- Lyricscope shells out to **FFmpeg** with paths you provide. Treat untrusted
  caption/ASS paths carefully in multi-user environments.
- Do not commit API keys, `.env` files, or private media into pull requests.
