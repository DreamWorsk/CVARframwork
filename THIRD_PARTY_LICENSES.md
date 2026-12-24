# Third-party licenses

AR Studio 0.9.0 redistributes the libraries below. This file is a notice, not a legal opinion. Qt/PySide6 distribution is **not** automatically compliant just because the editor uses PySide6.

The Windows build is PyInstaller **onedir**: Qt, OpenCV, NumPy and Python DLLs stay as separate files next to the executable. That layout is required so a recipient can replace LGPL libraries.

If a license term is unclear for a planned store listing, resolve it before release.

## PySide6 / Qt / Shiboken6

- Version: 6.12.1
- License: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only (commercial Qt license is a separate option and is **not** used here)
- Project: https://www.qt.io/ / https://pyside.org
- Notices: keep Qt and PySide6 copyright notices; provide this file with the binary package.
- LGPL notes for this distribution:
  - Libraries are dynamically loaded from the onedir `_internal` folder, not statically linked into a single opaque binary.
  - Recipients must be able to replace those DLLs with a compatible build. The Qt files live under `_internal/PySide6/` and `_internal/shiboken6/`.
  - Corresponding source for Qt 6.12.1 / PySide6 6.12.1 is available from the upstream projects above. This package does not vendor the full Qt source tree; the exact versions and download locations are listed here and in `licenses/`.
  - Full LGPL-3.0 and GPL-3.0 texts are copied into `licenses/`.
  - Do not remove `LicenseRef-Qt-Commercial.txt` or other notices that ship with the wheels if they are copied into the package.

This application currently chooses the LGPL path. It does **not** claim a commercial Qt license.

## OpenCV (`opencv-python`)

- Version: 5.1.0.95 (package), runtime `cv2` 5.1.0
- License: Apache License 2.0
- Project: https://opencv.org / https://github.com/opencv/opencv-python
- Notices: Apache 2.0 requires retaining copyright and license notices. See `cv2/LICENSE.txt` and `cv2/LICENSE-3RD-PARTY.txt` in the installed wheel; copies belong with the distribution.
- ArUco in this environment is part of `opencv-python` (`cv2.aruco`, `DICT_4X4_50`). `opencv-contrib-python` is not required here.

## NumPy

- Version: 2.5.4
- License: BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0
- Project: https://numpy.org
- Notices: retain the BSD copyright notice.

## PyYAML

- Version: 6.0.5
- License: MIT
- Project: https://pyyaml.org
- Notices: retain the MIT copyright notice.

## Pillow

- Version: 13.0.0
- License: MIT-CMU (HPND)
- Project: https://python-pillow.org
- Notices: retain the Pillow copyright notice.

## PyInstaller (build tool, bootloader)

- Used only to freeze the apps.
- License: GPLv2-or-later with a special exception that allows distributing frozen non-free programs.
- Project: https://pyinstaller.org
- The bootloader exception is why a closed or proprietary AR Studio binary may still be shipped. The exception does not relicense Qt.

## Not bundled

- PyOpenGL / GLFW: not installed, not used by Editor or Player.
- Ultralytics / YOLO / `plastic_best.pt`: legacy plastic pipeline, excluded from the freeze.
- `.blend` sources: authoring files, not runtime assets.

## Python runtime

The frozen apps include the CPython runtime used to build them (currently 3.15.x). CPython is under the PSF License. See https://docs.python.org/3/license.html
