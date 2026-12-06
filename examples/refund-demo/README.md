# refund-demo

A tiny Python service to try Code Village Post on. Copy it out of the plugin repo first, so it is its own git repository:

```bash
cp -r examples/refund-demo ~/refund-demo && cd ~/refund-demo
git init -q && git add -A && git commit -qm "refund demo"
python3 -m unittest discover -s tests   # 4 tests pass
```

Then open the folder in Claude Code and run:

```text
/village:init refund-demo           # path ".", write access, test command: python3 -m unittest discover -s tests
/village:dashboard
/village:start TASK.md
```
