# MLOps Batch Signal Pipeline

A minimal, deterministic, and Dockerized batch pipeline that computes a rolling-mean-based binary signal from OHLCV data.

## Project Structure

```
.
├── run.py           # Main pipeline script
├── config.yaml      # Pipeline configuration
├── data.csv         # Input OHLCV dataset (10,000 rows)
├── requirements.txt # Python dependencies
├── Dockerfile       # Container definition
├── metrics.json     # Sample output metrics
└── run.log          # Sample run log
```

## Local Run

### Prerequisites

```bash
pip install -r requirements.txt
```

### Run

```bash
python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log
```

## Docker

### Build

```bash
docker build -t mlops-task .
```

### Run

```bash
docker run --rm mlops-task
```

The container runs the pipeline automatically, prints metrics JSON to stdout, and exits with code `0` on success or non-zero on failure.

## Configuration (`config.yaml`)

| Field     | Type    | Description                        |
|-----------|---------|------------------------------------|
| `seed`    | int     | Random seed for reproducibility    |
| `window`  | int     | Rolling mean window size           |
| `version` | string  | Pipeline version tag               |

## Processing Logic

1. Load and validate config (required fields: `seed`, `window`, `version`)
2. Set `numpy` random seed
3. Load and validate CSV (must contain `close` column, must be non-empty)
4. Compute rolling mean on `close` with the configured `window`
5. Drop first `window-1` rows where rolling mean is NaN
6. Generate signal: `1` if `close > rolling_mean`, else `0`
7. Compute and write metrics

## Example `metrics.json`

```json
{
  "version": "v1",
  "rows_processed": 9996,
  "metric": "signal_rate",
  "value": 0.4991,
  "latency_ms": 130,
  "seed": 42,
  "status": "success"
}
```

## Error Output

If the job fails for any reason, `metrics.json` will contain:

```json
{
  "version": "v1",
  "status": "error",
  "error_message": "Description of what went wrong"
}
```
