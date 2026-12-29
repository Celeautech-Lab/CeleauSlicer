# Security

CeleauSlicer slices models and composes G-code series on your computer. This page says
what it touches, what it does not protect against, and how to report a problem.

## Reporting a problem

Write to **celeautech.contact@gmail.com** (the contact of the [license](LICENSE)).
Please do not open a public issue for a vulnerability. Describe what you saw and
how to reproduce it, **without your real files or paths**: use made-up values.

## What the application does

* No telemetry and no account. **If you say yes when it asks (or in Settings → About)**, `src/updates.py` asks
  `github.com` once a day at most for the address of the latest version. The request holds the name of the
  application, nothing about you, your version nor your parts; GitHub sees your Internet address. The answer is
  only read for a number, and nothing is downloaded nor installed.
* The rest of the network code is in `src/printers/`: it
  contacts the printer addresses you typed, after you press Connect or Recognize.
  Public Internet addresses are refused. Most of these connections are not
  encrypted (HTTP, WebSocket): anyone on the same network can read them. Bambu Lab
  printers use TLS with a certificate they sign themselves: it is stored at the
  first connection, as SSH does, and a different one is refused afterwards. If the printer declares a camera, its
  pictures are read from the address declared there, on the local network only,
  while the Printer page is on screen; they are not saved, and the API key is never
  sent to the camera. The addresses, keys, access codes and passwords
  are stored in clear in `settings.json`, never in a `.celeau` or G-code file. The documentation is
  inside the application; links and the Source code button only open your web browser.
* **With the AI connector (`src/assistant/`), off by default:** while the window is open, a server listens on
  `127.0.0.1` only. Every request needs a key: the one of the bridge (a file readable by your user only), one that you
  made, or a token given to an AI service after you typed, on its authorization page, a code shown in the window (eight
  digits, ten minutes, five tries, once). Only SHA-256 digests of keys and tokens are stored. Unknown host names and
  origins are refused, so a web page cannot reach it through your browser. If you publish it with a tunnel (Tailscale
  Funnel), the name of your computer becomes public, and anybody can knock: without the code, they get nothing.
  The AI reads file names in the folders you chose, settings, printer states, and pictures of the plate or of the
  camera when it asks for them; these go to the company that runs it. It never gets the content of models, addresses,
  keys, or folder paths. It cannot give G-code or temperatures, nor start over a running print. A tunnel client that
  you run is not part of this application.
* **Plugins of other people:** a plugin is a program with your rights on your computer. Python cannot hold it in a cage, and the
  application does not pretend to. Before you agree, its file is read without being run, and the page shows what it seems to use
  (network, files, other programs); a dishonest author can hide it. Afterwards, a file that changed is not loaded. A plugin that
  fails is named; after a start that does not end, the next one leaves them all out, as `--no-plugins` does. The G-code it changes is
  refused if it heats more than the profile, leaves the bed or homes the printer: this is against mistakes, not against malice. A
  `.celeau` file or a profile never installs nor turns on a plugin of someone else.
* It reads the models, `.celeau` series and G-code folders you open.
* It writes only what you ask for: `.celeau` series, G-code, the production
  sheet, tagged copies in `tagged/`, and its own `settings.json` and
  `profiles.json` in your user configuration folder. While it runs, it keeps the
  sliced plates in a temporary folder, deleted when the window closes.
* With the engineer mode, `lab.db` in the same folder keeps the measured materials
  and the history of the generated files (names and settings, no folder path).
* A `.celeau` file holds models, settings, G-code and the transition. It never
  holds a path, a user name or a host name. Output files are
  written to a temporary file first and renamed when complete.
* Nothing in the repository or in the builds is specific to a user, a host or a
  machine. The traceability header of the output holds file names and SHA-256
  digests, never folder paths.

## What it does not protect against

* **An AI can be wrong, or be misled** by a text that it reads elsewhere. That is why a start asks for your agreement on the
  screen by default. If you allow a start from the chat, nobody checks the bed for you.
* **The G-code is trusted.** The checks (tags, compatibility, commands inside a
  body, machine limits) read comments and a few commands; they are not a G-code
  simulation and cannot prove that a series is safe for your machine. Review the
  output and test a transition without a part before a production series.
* **The binaries are not signed** by Apple or Microsoft. GitHub shows the SHA-256 of
  each file on the Releases page: compare it with your download
  (`Get-FileHash FILE` in PowerShell, `sha256sum FILE` on Linux, `shasum -a 256 FILE` on macOS).
* Anyone who can write to your source folder or to `settings.json` can change
  what gets generated.
