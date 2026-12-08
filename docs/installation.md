# Installation

## 1. Python

Install **Python 3.8 or newer**. Python 3.10+ is recommended.

On Windows, tick **Add Python to PATH** during installation.

Check it:

```bash
python --version
```

If `python` is not recognised, try `py --version` and use `py` instead of
`python` in the commands below.

## 2. ffmpeg

The toolkit needs ffmpeg to read and write subtitle tracks.

It looks for ffmpeg in this order:

1. The `FFMPEG` environment variable (full path to the executable).
2. `ffmpeg` in `PATH`.
3. An automatic install of the `imageio-ffmpeg` Python package.

### Option A: system ffmpeg

- **Windows**: download a build from <https://www.gyan.dev/ffmpeg/builds/> or
  install it with `winget install Gyan.FFmpeg`, then reopen the terminal.
- **macOS**: `brew install ffmpeg`
- **Debian/Ubuntu**: `sudo apt install ffmpeg`

Check it:

```bash
ffmpeg -version
```

### Option B: Python package

```bash
python -m pip install imageio-ffmpeg
```

The script will find it automatically. You can also point `FFMPEG` at the
executable if you prefer:

```bat
set FFMPEG=C:\path\to\ffmpeg.exe
```

## 3. Get the toolkit

```bash
git clone https://github.com/<your-user>/subtitle-toolkit.git
cd subtitle-toolkit
```

Or download the ZIP from GitHub and extract it.

## 4. Optional dependency file

If you want to install the optional dependency in one command:

```bash
python -m pip install -r requirements.txt
```

## 5. First check

```bash
python mkv2subs.py --help
```

You should see the option list.

List the subtitle tracks of a video:

```bash
python mkv2subs.py "video.mkv" --list-tracks
```

## 6. Windows launchers

The `.cmd` files are optional convenience wrappers:

- `make_subtitle.cmd` - drag and drop one MKV, or run it from a console.
- `process_all.cmd` - process every MKV in the folder.

They call `python` from `PATH`. If Python is installed as `py`, edit the `.cmd`
files and replace `python` with `py`.

## Next steps

- [Configure the series](configuration.md)
- [Choose the right track](track-selection.md)
- [Process the whole folder](batch-processing.md)
