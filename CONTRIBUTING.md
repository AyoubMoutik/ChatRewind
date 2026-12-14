# Contributing to ChatRewind

Use a branch and describe the change and how you tested it in your pull request.
Run `python -m unittest -v` from the project root. The tests use a temporary
fictional database and require neither a phone nor a backup.

After changing the template or JavaScript, run `python build_demo.py` and open
`demo.html` locally. Check year selection, Wrapped navigation and image export.
Use only fictional examples in issues, screenshots and commits. Review
`git diff --cached --stat` before committing. See [SECURITY.md](SECURITY.md)
for private reporting.
