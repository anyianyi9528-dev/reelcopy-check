# reelcopy-check

Did every file on the camera card make it to the SSD? A copied clip can have
the right name and size and still contain different bytes. This offline Python
tool compares relative paths, checks sizes, then reads both copies in 1 MiB
chunks and compares SHA-256 digests. It includes audio, sidecars and hidden
files. It never copies, repairs, deletes or uploads your footage.

## Quick start

Download this repository and extract it. From that directory, run the script
with Python 3.10 or newer. No third-party packages are required. Finish the
transfer first and keep both folders idle during the check.

~~~sh
python3 reelcopy.py "/Volumes/CARD/DCIM" "/Volumes/SSD/Shoot/DCIM"
~~~

On Windows, use PowerShell and the Python launcher.

~~~powershell
py -3 reelcopy.py "E:\DCIM" "D:\Shoot\DCIM" --exact
~~~

The first folder is the source. Pass corresponding folders at the same level.
For example, a source file at `100MEDIA/A001.MP4` must have the same relative
path in the copy. Names are compared case-sensitively.

## Read the result

Example with synthetic files, one of which changed without changing size.

~~~text
CHANGED sha256 'B.mov'
DIFFERENT  1/2 source files verified  4 bytes  0 extra
~~~

| Exit | Meaning | What to do |
| --- | --- | --- |
| 0 | Every source file matched. | Review any extra files. |
| 1 | Files are missing or different, or strict mode found extras. | Keep the originals. Check the listed paths and retry the transfer. |
| 2 | The check could not finish. | Resolve the reported problem and run again. |

- `--exact` treats extra files in the copy as differences. By default the tool reports them without failing.
- `--json` prints one JSON object for scripts. A completed check includes relative file names. Errors may include absolute paths. Review reports before sharing them.
- Only regular files count. Empty directories, timestamps, permissions and extended attributes are outside the comparison. An empty source is an error.
- A scan rejects overlapping roots, links or reparse points it encounters, and corresponding files with the same device and inode when detectable. Use trusted, separate folders. The tool checks for changes during the run but cannot take an atomic snapshot or detect every race.
- A match says the copies agree. It cannot tell whether the original clip plays correctly or whether the disks are independent. Keep another verified backup before reusing a card.

## Development

Run the local tests with `python3 -m unittest -v`. They use disposable synthetic
files. To report a problem, include your OS, Python version, flags, exit code
and a small synthetic reproduction. Please omit real footage and private paths.
For changes, add a regression test and describe any change to the JSON output.

Planned work includes testing removable drives on Windows and macOS and
adding a portable checksum manifest for later verification without the card.

## 中文速览

先完成拷贝，再按“原始目录、备份目录”的顺序运行。工具会逐个核对相对路径、大小和文件内容。
默认列出备份目录中多出的文件，加 `--exact` 后多出的文件也会导致比对失败。
退出码 0 表示所有源文件均匹配，1 表示存在差异，2 表示检查未完成。
工具不会改写素材。核验一致也无法证明原片可以播放，清卡前请另存一份独立备份。

## License

[MIT](LICENSE)
