# Opportunity score

Read this file when explaining, changing, or auditing product rankings.

The score is a transparent relative index within the supplied dataset:

- Current sales percentile: 35%
- Current revenue percentile: 25%
- Sales-growth percentile: 25%
- Commission-rate percentile: 15%

For each product, calculate percentile ranks for available factors. Reweight across only the factors available for that product, then scale to 0–100.

Implications:

- A score of 90 means the product ranks strongly relative to other rows in the same file.
- It does not estimate profit, future sales, product-market fit, or compliance risk.
- Scores from different exports are not directly comparable unless the source scope and field coverage match.
- When an entire factor is unavailable, expose the omission in `data_quality.warnings`.
