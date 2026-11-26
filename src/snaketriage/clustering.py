from __future__ import annotations

import json
import logging
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import umap
from sklearn import cluster, metrics
from keybert import KeyBERT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ClusterEmbeddings:
    def __init__(self, embeddings: np.ndarray, issues: list[dict[str, str]]):
        self.embeddings = np.asarray(embeddings, dtype=float)
        if self.embeddings.ndim == 1:
            self.embeddings = self.embeddings.reshape(1, -1)
        self.issues = issues
        self.repo_owner: str | None = None
        self.repo_name: str | None = None
        self.labels: np.ndarray | None = None

    @staticmethod
    def _normalize_text(raw: str | None) -> str:
        if not raw:
            return ""
        text = raw.replace("\r", " ")
        text = text.replace("\n", " ")
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _abbreviate_title(self, title: str, max_len: int = 75) -> str:
        if not title:
            return ""
        if len(title) <= max_len:
            return title
        return title[:max_len].rstrip() + "..."

    def _buttonify(self, input: str, age_relative: float) -> str:
        if age_relative >= 0.67:
            return f"{{bdg-danger}}`{input}`"
        elif age_relative >= 0.33:
            return f"{{bdg-warning}}`{input}`"
        else:
            return f"{{bdg-success}}`{input}`"

    def pick_representative_issues(
        self,
        cluster_id: int,
        *,
        top_k: int = 5,
        max_per_cluster: int | None = None,
    ) -> list[dict[str, object]]:
        """Select issues closest to the cluster centroid."""
        if self.labels is None:
            raise ValueError("Labels have not been computed yet.")

        members = [idx for idx, label in enumerate(self.labels) if label == cluster_id]
        if not members:
            return []

        cluster_vectors = self._normalize_embeddings()[members]
        centroid = cluster_vectors.mean(axis=0)
        centroid_norm = np.linalg.norm(centroid)
        if centroid_norm == 0:
            centroid_norm = 1.0
        centroid = centroid / centroid_norm

        sims = cluster_vectors @ centroid
        ranked = sorted(
            zip(members, sims.tolist()),
            key=lambda item: item[1],
            reverse=True,
        )

        selected: list[dict[str, object]] = []
        seen: set[int] = set()
        limit = max_per_cluster if max_per_cluster is not None else top_k
        for idx, score in ranked:
            if len(selected) >= limit:
                break
            if idx in seen:
                continue
            issue = dict(self.issues[idx])
            issue["score"] = float(score)
            selected.append({"index": idx, **issue})
            seen.add(idx)

        return selected

    def extract_cluster_phrases(
        self,
        cluster_id: int,
        *,
        top_n: int = 8,
        min_phrase_len: int = 2,
        max_phrase_len: int = 4,
        min_score: float = 0.33,
    ) -> list[dict[str, float]]:
        """Extract likely key phrases from the titles and bodies of the cluster's issues."""
        if self.labels is None:
            raise ValueError("Labels have not been computed yet.")

        members = [idx for idx, label in enumerate(self.labels) if label == cluster_id]
        if not members:
            return []

        doc = " ".join(
            f"{self.issues[idx].get('title', '')} {self.issues[idx].get('body', '')}"
            for idx in members
        )
        kw_model = KeyBERT()
        keywords = kw_model.extract_keywords(
            doc,
            keyphrase_ngram_range=(min_phrase_len, max_phrase_len),
            stop_words="english",
            use_mmr=True,
            diversity=0.5,
            top_n=top_n,
        )
        return [{kw: float(score)} for kw, score in keywords if score >= min_score]

    def summarize_cluster(
        self,
        cluster_id: int,
        *,
        top_k: int = 5,
        top_n_phrases: int = 8,
    ) -> dict[str, object]:
        representatives = self.pick_representative_issues(cluster_id, top_k=top_k)
        phrases = self.extract_cluster_phrases(cluster_id, top_n=top_n_phrases)
        return {
            "cluster_id": int(cluster_id),
            "representative_issues": [
                {
                    "number": issue.get("number"),
                    "title": issue.get("title"),
                    "url": issue.get("url"),
                    "score": issue.get("score"),
                }
                for issue in representatives
            ],
            "key_phrases": phrases,
        }

    def _normalize_embeddings(self) -> np.ndarray:
        if self.embeddings.size == 0:
            raise ValueError("No embeddings were provided for clustering.")
        normalized = np.asarray(self.embeddings, dtype=float)
        norms = np.linalg.norm(normalized, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return normalized / norms

    def determine_optimal_clusters(
        self,
        min_clusters: int = 2,
        max_clusters: int | None = None,
    ) -> int:
        """Pick the number of clusters using silhouette-score optimisation."""
        embeddings = self._normalize_embeddings()
        n_samples = len(embeddings)

        if n_samples < 2:
            return 1

        # max clusters not lower then min, not greater then number of samples / 2
        if max_clusters is None:
            max_clusters = max(min_clusters, n_samples // 2)

        best_k = min_clusters
        best_score = float("-inf")

        for n_clusters in range(min_clusters, max_clusters + 1):
            if n_clusters >= n_samples:
                break

            labels = cluster.KMeans(
                n_clusters=n_clusters,
                n_init=10,
                random_state=42,
            ).fit_predict(embeddings)
            unique_labels = np.unique(labels)
            if len(unique_labels) < 2:
                continue

            score = metrics.silhouette_score(
                embeddings,
                labels,
                metric="cosine",
            )
            if score > best_score:
                best_score = score
                best_k = n_clusters

        logger.info(
            "Optimal cluster count selected by silhouette score: %s (score=%.4f)",
            best_k,
            best_score,
        )
        return best_k

    def cluster_embeddings(
        self,
        output_dir: Path | None = None,
        min_clusters: int = 2,
        max_clusters: int | None = None,
        *,
        repo_owner: str | None = None,
        repo_name: str | None = None,
    ) -> np.ndarray:
        logger.info("Clustering embeddings...")
        self.repo_owner = repo_owner
        self.repo_name = repo_name
        n_clusters = self.determine_optimal_clusters(
            min_clusters=min_clusters,
            max_clusters=max_clusters,
        )

        normalized = self._normalize_embeddings()
        kmeans = cluster.KMeans(
            n_clusters=n_clusters,
            n_init=10,
            random_state=42,
        )
        self.labels = kmeans.fit_predict(normalized)
        cluster_counts = np.bincount(self.labels)
        logger.info(
            "Assigned cluster labels:\n"
            + f"CLUSTER:   {np.unique(self.labels)}\n"
            + f"FREQUENCY: {cluster_counts}"
        )

        # export cluster figure and table
        if output_dir is not None:
            output_figure = output_dir / "issue_clusters.html"
            self.write_cluster_figure(output_figure)
            output_table = output_dir / "issue_clusters.csv"
            self.write_cluster_table(output_table)
            self.write_cluster_summaries(output_dir / "issue_cluster_summaries.json")

        return self.labels

    def write_cluster_figure(
        self,
        output_path: Path,
        *,
        n_neighbors: int | None = None,
        min_dist: float = 0.1,
        random_state: int = 42,
    ) -> Path:
        if self.labels is None:
            self.cluster_embeddings()

        embeddings = self._normalize_embeddings()
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        if len(embeddings) <= 1:
            two_dimensional = np.zeros((len(embeddings), 2), dtype=float)
        else:
            selected_neighbors = n_neighbors or min(15, max(2, len(embeddings) - 1))
            reducer = umap.UMAP(
                n_neighbors=selected_neighbors,
                min_dist=min_dist,
                metric="cosine",
                random_state=random_state,
                compatibility_layout=True,
            )
            try:
                two_dimensional = reducer.fit_transform(embeddings)
            except OSError:
                logger.warning(
                    "UMAP processing failed, possibly due to low number of issues.\n"
                    + "Returning an empty figure instead."
                )
                two_dimensional = np.zeros((len(embeddings), 2), dtype=float)

        issue_numbers = []
        issue_urls = []
        for index, issue in enumerate(self.issues):
            number = issue.get("number")
            issue_numbers.append(
                f"#{int(number)}" if number is not None else f"#{index + 1}"
            )
            issue_urls.append(issue.get("url") or "")

        figure = go.Figure()

        for cluster_id in sorted(np.unique(self.labels)):
            cluster_mask = self.labels == cluster_id
            indices = np.flatnonzero(cluster_mask)
            figure.add_trace(
                go.Scatter(
                    x=two_dimensional[indices, 0],
                    y=two_dimensional[indices, 1],
                    mode="markers+text",
                    text=[issue_numbers[i] for i in indices],
                    textposition="top center",
                    customdata=[[issue_urls[i], str(cluster_id)] for i in indices],
                    hovertemplate=(
                        "<b>%{text}</b><br>"
                        "<a href='%{customdata[0]}' target='_blank'>Open issue</a><br>"
                        "Cluster %{customdata[1]}<extra></extra>"
                    ),
                    marker={
                        "size": 9,
                        "opacity": 0.8,
                        "line": {"width": 1, "color": "rgba(0,0,0,0.4)"},
                    },
                    name=f"Cluster {cluster_id}",
                )
            )

        figure.update_layout(
            title=f"Issue clusters for {len(self.issues)} issues ({self.repo_owner}/{self.repo_name})",
            template="plotly_white",
            legend_title_text="Clusters",
            hovermode="closest",
            width=900,
            height=700,
        )
        figure.write_html(str(output_file), include_plotlyjs="cdn")
        logger.info("Saved interactive cluster figure to %s", output_file)
        return output_file

    def write_cluster_table(
        self,
        output_path: Path,
    ) -> Path:
        if self.labels is None:
            self.cluster_embeddings()

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # make a DataFrame from the issues and drop unnecessary columns
        df = pd.DataFrame(self.issues)
        df = df.drop(columns=["text", "body", "id"], errors="ignore")
        df["cluster_id"] = self.labels

        # add summary metrics based on number of comments, recent activity, etc.
        df["age_days"] = pd.Timestamp.now(tz="UTC") - pd.to_datetime(
            df["updated_at"], utc=True
        )
        age_max = df["age_days"].max()
        if age_max == pd.Timedelta(0):
            age_max = pd.Timedelta(1)
        df["age_relative"] = df["age_days"] / age_max
        comments_max = df["comments"].max()
        if not comments_max or pd.isna(comments_max):
            comments_max = 1
        df["comments_relative"] = df["comments"] / comments_max

        # format selected data items and sort table
        df = df.sort_values(["cluster_id", "age_relative"], ascending=[True, True])
        df["number"] = df["number"].where(
            df["url"].isna(), "[" + df["number"].astype(str) + "](" + df["url"] + ")"
        )
        df["title"] = df["title"].apply(self._abbreviate_title)
        df["age_days"] = df.apply(
            lambda row: self._buttonify(
                str(row["age_days"].days) + " days", row["age_relative"]
            ),
            axis=1,
        )
        df["comments"] = df.apply(
            lambda row: self._buttonify(
                str(row["comments"]), row["comments_relative"]
            ),
            axis=1,
        )
        df["created_at"] = pd.to_datetime(df["created_at"], utc=True).dt.date
        df["updated_at"] = pd.to_datetime(df["updated_at"], utc=True).dt.date

        # export CSV files to disk, one for each cluster
        for cluster_id, cluster_df in df.groupby("cluster_id"):
            cluster_output = output_file.parent / f"issue_cluster_{cluster_id}.csv"
            cluster_df = cluster_df[
                [
                    "number",
                    "title",
                    "created_at",
                    "updated_at",
                    "comments",
                    "age_days",
                ]
            ]
            cluster_df.to_csv(cluster_output, index=False, header=False)
            logger.info("Saved cluster table to %s", cluster_output)

        return output_file

    def write_cluster_summaries(
        self,
        output_path: Path,
        *,
        top_k: int = 5,
        top_n_phrases: int = 8,
    ) -> Path:
        if self.labels is None:
            self.cluster_embeddings()

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        summaries = {}
        for cluster_id in sorted(np.unique(self.labels)):
            summaries[int(cluster_id)] = self.summarize_cluster(
                cluster_id,
                top_k=top_k,
                top_n_phrases=top_n_phrases,
            )

        with output_file.open("w", encoding="utf-8") as fh:
            json.dump(summaries, fh, ensure_ascii=False, indent=2)

        logger.info("Saved cluster summary metadata to %s", output_file)
        return output_file
