# Changelog

The form follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [0.1.0] - 2026-12-23

### Added

- Run `issue-sorter run` on exported issues and get a suggested type, labels and priority for each.
- Give your own list of labels. No other label is ever suggested.
- Sort without a model, with fixed word lists, or with a program of your choice.
- Get each suggestion as a short comment with a fixed layout, or as one JSON line with `--json`.
- Try it on a demo with `python3 demo/run.py`.
- Check what a taken-over model could put into a comment with `python3 -m issue_sorter.attack`.
