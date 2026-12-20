# dev/: developer tools

These scripts test the app and rebuild the shared files. They are not part of the app and are not put in the zip.
Run them from the project folder (one level up). Each script's first lines explain how to use it.
The full list and commands are in `../PROGRESS_LOG.md` under "How to run and check".

- `e2e.py`: 109 scenario checks. Uses SQLite by default, so MySQL is not needed.
- `build_guide.py`: rebuilds `Health_Portfolio_Project.md`.
- `make_share_zip.py`: rebuilds `Health_Portfolio_App.zip`.
- `run_sql.py`, `drop_test.sql`: run SQL on your MySQL, for example to set up the throwaway `healthcare_test` database.
- `run_sqlite.py`: the SQLite stand-in that `e2e.py` uses.
- `config_template.py`, `share_README.md`, `guide_template.md`: the source files for the guide and the zip.
