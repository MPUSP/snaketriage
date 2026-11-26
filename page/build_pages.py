import re
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pathlib import Path
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def slugify(value):
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    value = value.strip("-")
    return value


def build_pages():

    # import jinja templates
    env = Environment(
        loader=FileSystemLoader("_templates"),
        autoescape=select_autoescape(),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["slugify"] = slugify
    logger.info("Jinja environment initialized.")

    # import cluster data
    input = Path("../data/clusters")
    summary = input / "issue_cluster_summaries.json"

    if input.exists() and input.is_dir():
        if summary.exists():
            logger.info("Summary file found at %s", summary)
            with open(summary, "r", encoding="utf-8") as f:
                summary_data = json.load(f)
        else:
            logger.warning("Summary file not found at %s", summary)
            summary_data = {}
        list_csv = []
        for csv in input.glob("issue_cluster_*.csv"):
            cluster_id = csv.name.removesuffix(".csv").split("_")[-1]
            key_phrases = summary_data.get(cluster_id, {}).get("key_phrases", [])
            key_phrases = [
                {"phrase": kw, "score": score}
                for kw_dict in key_phrases
                for kw, score in kw_dict.items()
            ]
            list_csv.append(
                {
                    "cluster_table": csv,
                    "cluster_id": cluster_id,
                    "cluster_keyphrases": key_phrases,
                }
            )
        list_csv = sorted(list_csv, key=lambda x: x["cluster_id"], reverse=False)
    else:
        list_csv = []

    logger.info(
        f"Cluster data imported successfully from {input} ({len(list_csv)} files)"
    )

    # render index page
    template = env.get_template("index.md")
    output = "index.md"

    md_rendered = template.render(input=list(list_csv))
    output_path = Path(output)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(md_rendered)
    logger.info("Index page written to %s", output_path)
    return None
