# Technology Stack

## Runtime

| Technology | Version | Use |
|---|---|---|
| Python | >= 3.13 | Language |
| tkinter / ttk | With Python | Window; ttk "clam" theme with custom styles |
| requests | ~=2.32.5 | HTTP |
| pandas | ~=2.3.3 | Match tables and statistics |
| pillow | ~=12.0.0 | Decode and resize images; Tk images |
| matplotlib | ~=3.10.7 | Charts inside tkinter (TkAgg canvas) |
| python-dotenv | ~=1.1.1 | Only for the paused Valorant script |

Versions are those asked for in `requirements.txt`; installed versions were not checked.

## Development

| Tool | Version | Use |
|---|---|---|
| pytest | Not pinned | Tests |
| Black | Not pinned | Formatting, line length 100 |
| Ruff | Not pinned | Linting: E, F, I, B, UP |
| PyInstaller | Not pinned | Builds `SabreTracker3.exe` |
| GitHub Actions | `ubuntu-latest`, Python 3.13 | Checks |

## Platform

- Target: Windows desktop. The Segoe UI font comes with Windows and is not bundled.
- Checks run on Linux without a display.
- No database, server, container or cloud infrastructure.

## What the UI toolkit allows

General tkinter facts that matter for a livelier look:

- `tk.Frame` and `tk.Label` have square corners and one solid colour. Rounded corners, gradients, glows and see-through layers need a `tk.Canvas` or an image drawn with Pillow; both are already used in the app.
- Animation is done with repeated `after` calls on the main thread.
- tkinter cannot load a font file by itself; a custom font would need a Windows call and an entry in the build spec.
- matplotlib charts take their own colours and are not styled by ttk.

A third-party widget library is possible but adds a dependency and bundled files; the limits are in `dependencies.md`.
