# How to Push Your BI Lead Work to GitHub (VS Code Terminal)

1. Open **VS Code** and open your cloned `smart_factory_project` folder.
2. Copy the folders from `bi_lead_deliverables` (`notebooks/`, `python/`, `data/clean/`, `logs/`, `sql/`, `powerbi/`, `docs/`) into your `smart_factory_project` folder.
3. Open the VS Code Terminal (`Ctrl + ~`) and run:

```bash
git checkout -b bi-lead
git status
git add .
git commit -m "BI Lead: profiling notebook, cleaning scripts, Gold SQL, DAX, docs"
git push -u origin bi-lead
```

4. Open GitHub in your browser, click **Compare & pull request**, and ask a teammate to review and merge into `main`.
