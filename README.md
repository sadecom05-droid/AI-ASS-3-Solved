# Intelligent University Timetable Scheduler

Python implementation for Assignment 3. It includes custom Genetic Algorithm (GA) and Simulated Annealing (SA) search, a standard-library web interface, CSV export, disruption repair, a synthetic dataset, and reproducible experiments.

## Run

Requires Python 3.10+; no third-party packages are needed.

```bash
python run_experiments.py
python app.py
```

Open http://127.0.0.1:8000. The page can load a JSON dataset, run GA or SA, export a CSV, and repair after a teacher becomes unavailable or a room closes. The initial dataset is synthetic and should be replaced with advisor-approved, anonymized data before institutional use.

## Files

- `scheduler.py`: validation, model, objective, GA, SA, repair, export.
- `data.json`: synthetic courses, sections, teachers, rooms, and availability/preferences.
- `app.py`: local web interface to run either solver, view/export a timetable, and repair after a disruption.
- `run_experiments.py`: repeated-seed comparison, 50/100/150% scaling, parameter study, and CSV results.
- `report.md`: report draft with model, results, limitations, ethics, and contribution statement template.
- `report.docx`: formatted report for editing and submission.
- `sample_timetable.png`: generated GA timetable figure for the report/demo.
- `sample_timetable.csv`: matching per-meeting export.
- `convergence.svg`: GA/SA best-cost comparison plot for seed 0.
- `convergence.png`: report-ready convergence chart (created by the optional image script).

The core search operators and objective are implemented directly in Python. The search is stochastic: results vary by seed and are evidence for this generated instance, not a guarantee of performance on university data.

The experiment/app workflows need no third-party packages. The optional report builder uses `python-docx`, and the sample timetable image builder uses Pillow.
