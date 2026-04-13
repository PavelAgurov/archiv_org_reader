# arXiv Article Fetcher

A simple CLI tool to stay up-to-date with new academic papers on arXiv. It fetches articles matching your search terms, translates them to your preferred language, and organizes them by topic.

## What it does

- Searches arXiv for articles matching specified terms (in title or abstract)
- Filters by date range (last N days)
- Translates title and summary to your language using OpenAI
- Detects article topic automatically (physics, math, ml, medicine, etc.)
- Saves articles into topic-based folders
- Skips already downloaded articles

## Requirements

- Python 3.10+
- OpenAI API key (set as `OPENAI_API_KEY` environment variable)

## Install

```bash
pip install -r requirements.txt
```

Dependencies:
- `arxiv` - arXiv API client
- `openai` - translation via OpenAI
- `pydantic` - structured output parsing
- `PyYAML` - config file parsing

## Config

Create `config.yaml`:

```yaml
data_dir: data                # output directory
translate: true               # enable translation
translate_language: Russian   # target language (Russian, German, Chinese, etc.)
simplify: true                # simplify text for non-experts
openai_model: "gpt-4.1-mini"  # OpenAI model for translation
max_days: 5                   # fetch articles from last N days
max_count: 100                # max articles to fetch (0 = unlimited)
search_terms:                 # search terms (title OR abstract)
  - GenAI
  - LLM
  - AI
```

### Config parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `data_dir` | Output directory for saved articles | `data` |
| `translate` | Enable/disable translation | `false` |
| `translate_language` | Target language for translation | `Russian` |
| `simplify` | Simplify text for non-expert readers | `false` |
| `openai_model` | OpenAI model to use | `gpt-4.1-mini` |
| `max_days` | Fetch articles from last N days | `5` |
| `max_count` | Maximum articles to fetch (0 = no limit) | `0` |
| `search_terms` | List of terms to search in title/abstract | `[]` |

## Usage

### Direct Python

```bash
python rss_arxivorg.py
```

Or with custom config:

```bash
python rss_arxivorg.py myconfig.yaml
```

### Windows CMD

```bat
run_search.cmd
```

Or:

```bat
run_search.cmd config.yaml
```

## Output structure

Articles are saved as text files organized by topic:

```
data/
├── ml/
│   ├── 2602.12345v1.txt
│   └── 2602.12346v1.txt
├── physics/
│   └── 2602.12347v1.txt
├── medicine/
│   └── 2602.12348v1.txt
└── economics/
    └── 2602.12349v1.txt
```

Each file contains:

```
Title: [Translated title]
Link: http://arxiv.org/abs/2602.12345v1
Published: 2026-02-26T18:40:28+00:00

[Translated summary]
```

## How it works

1. Builds search query from `search_terms` (e.g., `ti:"GenAI" OR abs:"GenAI" OR ti:"LLM" OR abs:"LLM"`)
2. Fetches articles from arXiv API sorted by submission date
3. Filters articles within `max_days` range
4. For each new article:
   - Sends title and summary to OpenAI for translation
   - OpenAI returns translated text + detected topic
   - Saves to `data/{topic}/{arxiv_id}.txt`
5. Skips articles that already exist in any subfolder

## Environment variables

- `OPENAI_API_KEY` - OpenAI API key (required for translation)
- `OPENAI_KEY` - alternative name for API key

---

# Article Reviewer

`review.py` is an interactive terminal tool for going through downloaded articles and sorting them into "selected" or "trash".

<img width="1114" height="557" alt="image" src="https://github.com/user-attachments/assets/56c6cb47-e34f-4184-af86-830de2bc1a4f" />


## Usage

```bash
python review.py
```

Or with a custom config:

```bash
python review.py myconfig.yaml
```

## How it works

1. Reads `data_dir` from the config file
2. Collects all `.txt` files, skipping `~trash` and `~selected` folders
3. Displays each article one by one in the terminal
4. Waits for a keypress to decide what to do with it

## Controls

| Key | Action |
|-----|--------|
| `Enter` | Move to `~selected` |
| `Del` | Move to `~trash` |
| `Esc` | Quit |
| Any other key | Skip (go to next article) |

## Output structure

Sorted articles are placed into subfolders inside `data_dir`:

```
data/
├── ~selected/
│   └── ml/
│       └── 2602.12345v1.txt
├── ~trash/
│   └── physics/
│       └── 2602.12347v1.txt
└── ml/
    └── 2602.12346v1.txt   ← not yet reviewed
```

> **Note:** Windows only — uses `msvcrt` for raw keypress detection.
