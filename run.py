import argparse
import json
import logging
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml


def setup_logging(log_file: str) -> logging.Logger:
    logger = logging.getLogger("mlops_job")
    logger.setLevel(logging.DEBUG)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    fh = logging.FileHandler(log_file)
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    return logger


def load_config(config_path: str) -> dict:
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    with open(path) as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        raise ValueError("Config must be a YAML mapping")
    required = {"seed", "window", "version"}
    missing = required - cfg.keys()
    if missing:
        raise ValueError(f"Config missing required fields: {missing}")
    if not isinstance(cfg["seed"], int):
        raise ValueError("Config 'seed' must be an integer")
    if not isinstance(cfg["window"], int) or cfg["window"] < 1:
        raise ValueError("Config 'window' must be a positive integer")
    if not isinstance(cfg["version"], str):
        raise ValueError("Config 'version' must be a string")
    return cfg


def load_data(input_path: str) -> pd.DataFrame:
    path = Path(input_path)
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    try:
        df = pd.read_csv(path)
    except Exception as e:
        raise ValueError(f"Failed to parse CSV: {e}")
    if df.empty:
        raise ValueError("Input CSV is empty")
    if "close" not in df.columns:
        raise ValueError("Input CSV missing required column: 'close'")
    return df


def compute_signal(df: pd.DataFrame, window: int) -> pd.DataFrame:
    df = df.copy()
    df["rolling_mean"] = df["close"].rolling(window=window).mean()
    # Drop first (window-1) rows where rolling mean is NaN
    df = df.dropna(subset=["rolling_mean"]).reset_index(drop=True)
    df["signal"] = (df["close"] > df["rolling_mean"]).astype(int)
    return df


def write_metrics(output_path: str, payload: dict) -> None:
    with open(output_path, "w") as f:
        json.dump(payload, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="MLOps batch signal pipeline")
    parser.add_argument("--input", default="data.csv", help="Path to input CSV")
    parser.add_argument("--config", default="config.yaml", help="Path to config YAML")
    parser.add_argument("--output", default="metrics.json", help="Path to output metrics JSON")
    parser.add_argument("--log-file", default="run.log", help="Path to log file")
    args = parser.parse_args()

    logger = setup_logging(args.log_file)
    start_time = time.time()
    logger.info("Job started")

    version = "v1"  # fallback before config is loaded

    try:
        # 1. Load + validate config
        logger.info(f"Loading config from: {args.config}")
        cfg = load_config(args.config)
        version = cfg["version"]
        seed = cfg["seed"]
        window = cfg["window"]
        logger.info(f"Config loaded — version={version}, seed={seed}, window={window}")

        # 2. Set seed
        np.random.seed(seed)
        logger.info(f"Random seed set: {seed}")

        # 3. Load + validate dataset
        logger.info(f"Loading dataset from: {args.input}")
        df = load_data(args.input)
        logger.info(f"Dataset loaded — rows={len(df)}, columns={list(df.columns)}")

        # 4. Compute rolling mean
        logger.info(f"Computing rolling mean with window={window}")
        df = compute_signal(df, window)
        rows_processed = len(df)
        logger.info(f"Rolling mean computed — rows after NaN drop: {rows_processed}")

        # 5. Generate signal
        signal_rate = round(float(df["signal"].mean()), 4)
        logger.info(f"Signal generated — signal_rate={signal_rate}")

        latency_ms = int((time.time() - start_time) * 1000)

        metrics = {
            "version": version,
            "rows_processed": rows_processed,
            "metric": "signal_rate",
            "value": signal_rate,
            "latency_ms": latency_ms,
            "seed": seed,
            "status": "success",
        }

        write_metrics(args.output, metrics)
        logger.info(f"Metrics written to: {args.output}")
        logger.info(f"Metrics summary: {json.dumps(metrics)}")
        logger.info("Job completed successfully")

        print(json.dumps(metrics, indent=2))
        sys.exit(0)

    except Exception as e:
        logger.error(f"Job failed: {e}", exc_info=True)
        latency_ms = int((time.time() - start_time) * 1000)
        error_metrics = {
            "version": version,
            "status": "error",
            "error_message": str(e),
        }
        try:
            write_metrics(args.output, error_metrics)
            logger.info(f"Error metrics written to: {args.output}")
        except Exception as write_err:
            logger.error(f"Failed to write error metrics: {write_err}")
        print(json.dumps(error_metrics, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
