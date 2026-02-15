# IMDb Season Trivia Bot

This repo includes a bot that:

1. Opens the IMDb season page (`tt9288030`, season 3).
2. Discovers up to 8 episode links.
3. Opens each episode's trivia page (`/trivia/?ref_=tt_ov_ql_3`).
4. Generates JSON + Markdown reports with trivia entries.

## Usage

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
python imdb_trivia_bot.py
```

Reports are generated in `reports/`:

- `reports/imdb_trivia_report.json`
- `reports/imdb_trivia_report.md`

## Notes

In restricted environments, IMDb may return `403 Forbidden`, which can prevent extraction.
The bot still generates reports and captures failures in the `error` field.
