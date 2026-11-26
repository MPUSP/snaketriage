---
notoc: true
description: "Snaketriage - cluster and triage Snakemake issues"
---

# Snaketriage

A static web page to cluster and triage [GitHub issues](https://github.com/snakemake/snakemake/issues) for the [Snakemake](https://snakemake.readthedocs.io) project. 

```{button-ref} docs/about
:ref-type: myst
:color: primary
:outline:
About Snaketriage
```

## Issue Overview

<!-- Include external HTML content -->
<iframe src="../data/clusters/issue_clusters.html" width="100%" height="700px"></iframe>

## Issue Clusters

{% for csv in input -%}

### Cluster {{ csv["cluster_id"] }}
(cluster-{{ csv["cluster_id"] }})=

**KEYPHRASES:**
{% for kw in csv["cluster_keyphrases"] %}
{% if kw["score"] >= 0.33 and kw["score"] < 0.5 %}
{bdg-lightgrey}`{{ kw["phrase"] }}`
{% endif %}
{% if kw["score"] >= 0.5 and kw["score"] < 0.75 %}
{bdg-muted}`{{ kw["phrase"] }}`
{% endif %}
{% if kw["score"] >= 0.75 %}
{bdg-dark}`{{ kw["phrase"] }}`
{% endif %}
{% endfor %}

<!-- add extra space -->
<br>

```{csv-table}
:header: issue,title,created,updated,comments,age
:class: sphinx-datatable
:width: 100%
:widths: auto
:file: {{ csv["cluster_table"] }}
```
{% endfor %}

## Contributing

- Issues are [automatically updated](docs/catalog), clustered and analyzed by the Snaketriage GitHub action
- The action runs every week if not otherwise triggered manually

<!-- Table of contents for static menu items -->
```{toctree}
:caption: Documentation
:maxdepth: 2
:hidden:

docs/about
{% for csv in input -%}
cluster-{{ csv["cluster_id"] }}
{% endfor %}
```
