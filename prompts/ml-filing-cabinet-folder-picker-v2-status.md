Agent: codex

Prompt: ml-filing-cabinet-folder-picker-v2-codex-prompt.md

Started: 2026-12-10T17:42:32.124Z

Last updated: 2026-12-10T17:46:32.247Z

State: running

    cabinet.py:385:        # A version folder inside this archive is already scanned as filed.
    cabinet.py:386:        if self.source.parent == self.archive / "runs" and RUN_FOLDER.fullmatch(self.source.name):
    cabinet.py:388:        if not self.source.is_dir():
    cabinet.py:389:            problems.append(f"Source folder is unavailable: {self.source}")
    cabinet.py:391:        yield from artifact_files(self.source, problems)
    cabinet.py:394:        if not safe_directory(self.archive) or linked(self.index_path):
    cabinet.py:395:            problems.append("The index or archive path is a link")
    cabinet.py:412:        if self.read_only or not safe_directory(self.archive) or linked(self.index_path):
    cabinet.py:414:        self.archive.mkdir(parents=True, exist_ok=True)
    cabinet.py:420:        for folder in children(self.archive / "runs", problems):
    cabinet.py:430:        for path, match in self.source_artifacts(problems):
    cabinet.py:454:                                 self.archive, self.report_roots, problems)
    cabinet.py:463:                with index_lock(self.archive):
    cabinet.py:481:        with index_lock(self.archive):
    cabinet.py:512:        for path, match in self.source_artifacts(problems):
    cabinet.py:513:            folder = self.archive / "runs" / f"v{version_number(match)}"
    # ML Filing Cabinet
    
    Browse, search, and file SNC experiment artifacts in a native Windows window. The app uses PySide6 and falls back to tkinter if the PySide6 import fails.
    
    Run from PowerShell.
    
    ```powershell
    & "C:\Users\Quant\Documents\iris\.venv314\Scripts\python.exe" -B "C:\Users\Quant\Documents\ml-cabinet-app\app.py"
    ```
    
    The source defaults to `C:\Users\Quant\Downloads`. The archive defaults to `C:\Users\Quant\Documents\ml-cabinet`. Use **Source folder…** and **Archive folder…** beside the filing button to choose existing folders. The app saves both paths in `settings.json` next to `app.py` and refreshes the run list after each change. Run details show which files are in the source and which are in the archive. Add `--read-only` to browse with filing, note edits, folder changes, and index writes disabled.
    
    **File new downloads** moves versioned results, manifests, and MLflow databases from the selected source into `runs\v<nn>\` inside the selected archive. The move works within one volume. A name collision leaves both copies in place. If a database has a SQLite sidecar, close MLflow before filing. Move a filed artifact back to the source to undo the move. The app flags unreadable artifacts in the run list and shows their filename and date.
    
    **Save note** stores the selected run’s note in `index.json` in the current archive. The app keeps saved notes when it rebuilds the index. Test counts come from the result files. When a result has no explicit count, the app counts its readable fact rows.
    
    The **Spec and reports** tab previews Markdown in place. The app finds the named spec in Documents and Downloads and scans top-level folders with names such as `ML`, `SNC reports`, or `machine-learning`. Add `--report-root "C:\path\to\folder"` for another report folder. The option can be repeated.
    Traceback (most recent call last):
      File "<string>", line 1, in <module>
        import tkinter as t; win=t.Tk(); print(win.tk.call('info','library')); win.destroy()
                                 ~~~~^^
      File "C:\Users\Quant\AppData\Local\Programs\Python\Python313\Lib\tkinter\__init__.py", line 2491, in __init__
        self.tk = _tkinter.create(screenName, baseName, className, interactive, wantobjects, useTk, sync, use)
                  ~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    _tkinter.TclError: Can't find a usable init.tcl in the following directories: 
        {C:\Users\Quant\AppData\Local\Programs\Python\Python313\tcl\tcl8.6}
    
    
    
    This probably means that Tcl wasn't installed properly.
    
    3.14.10 (tags/v3.14.10:b703b2c, Oct 25 2026, 17:36:52) [MSC v.1944 64 bit (AMD64)]
    PySide6 6.12.0
    
