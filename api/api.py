"""
US Causes of Death — Query CLI
================================
Query the US mortality dataset directly from the command line.
No server required — just run with Python.

Usage:
    python api.py <command> [options]

Commands:
    years           List all distinct years in the dataset
    states          List all distinct states / territories
    causes          List all distinct cause-of-death labels
    deaths          Return raw records (filterable)
    summary         Aggregate statistics for a filtered view
    top-causes      Causes ranked by total deaths
    top-states      States ranked by total deaths
    trend           Annual death totals for a cause and/or state

Common filter options (work on most commands):
    --year-start    Include records from this year (inclusive)
    --year-end      Include records up to this year (inclusive)
    --state         Filter by state name (case-insensitive)
    --cause         Filter by cause of death (case-insensitive)
    --limit         Max rows to display (default: 20)

Examples:
    python api.py summary
    python api.py summary --state California --cause "Heart disease"
    python api.py top-causes --n 5 --state Texas
    python api.py trend --cause "Cancer" --year-start 2005
    python api.py deaths --state Florida --year-start 2010 --year-end 2015 --limit 10
"""

import argparse
import json
import os
import sys

import pandas as pd

BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "US_Death_Causes.csv")


def load_data() -> pd.DataFrame:
    """Load and clean the CSV dataset.

    Returns:
        Cleaned DataFrame ready for querying.

    Raises:
        SystemExit: If the CSV file is not found.
    """
    if not os.path.exists(DATA_PATH):
        sys.exit(
            f"ERROR: Dataset not found at:\n  {DATA_PATH}\n"
            "Place 'US_Death_Causes.csv' in the data/ folder and try again."
        )

    df = pd.read_csv(DATA_PATH)
    df["Year"]                    = pd.to_numeric(df["Year"],                    errors="coerce")
    df["Deaths"]                  = pd.to_numeric(df["Deaths"],                  errors="coerce")
    df["Age-adjusted Death Rate"] = pd.to_numeric(df["Age-adjusted Death Rate"], errors="coerce")
    df.dropna(subset=["Year", "Deaths"], inplace=True)
    df["Year"] = df["Year"].astype(int)
    return df


def apply_filters(df: pd.DataFrame, args: argparse.Namespace) -> pd.DataFrame:
    """Apply CLI filter flags to a DataFrame.

    Checks for year_start, year_end, state, cause, and limit attributes
    on `args`; skips any that are absent or None.
    """
    if getattr(args, "year_start", None):
        df = df[df["Year"] >= args.year_start]
    if getattr(args, "year_end", None):
        df = df[df["Year"] <= args.year_end]
    if getattr(args, "state", None):
        df = df[df["State"].str.lower() == args.state.lower()]
    if getattr(args, "cause", None):
        df = df[df["Cause Name"].str.lower() == args.cause.lower()]
    limit = getattr(args, "limit", None)
    if limit:
        df = df.head(limit)
    return df

def print_json(data) -> None:
    """Pretty-print a dict or list as JSON."""
    print(json.dumps(data, indent=2, default=str))

def cmd_years(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """List all distinct years in the dataset."""
    years = sorted(df["Year"].unique().tolist())
    print_json({"count": len(years), "years": years})


def cmd_states(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """List all distinct states / territories."""
    states = sorted(df["State"].unique().tolist())
    print_json({"count": len(states), "states": states})


def cmd_causes(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """List all distinct cause-of-death labels."""
    causes = sorted(df["Cause Name"].unique().tolist())
    print_json({"count": len(causes), "causes": causes})


def cmd_deaths(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Return raw mortality records, optionally filtered."""
    df = apply_filters(df, args)
    if df.empty:
        print_json({"error": "No records matched the given filters."})
        return
    records = df.to_dict(orient="records")
    print_json({"count": len(records), "records": records})


def get_summary_data(df: pd.DataFrame) -> dict:
    """Compute aggregate summary statistics from a DataFrame.

    Importable by other modules (e.g. the dashboard) so the summary logic can
    be called directly without spawning a subprocess.

    Args:
        df: A filtered (or full) mortality DataFrame.

    Returns:
        A dict of summary statistics, or {"error": ...} if the DataFrame is empty.
    """
    if df.empty:
        return {"error": "No records matched the given filters."}

    return {
        "record_count":    int(len(df)),
        "total_deaths":    int(df["Deaths"].sum()),
        "mean_death_rate": round(float(df["Age-adjusted Death Rate"].mean()), 2),
        "min_death_rate":  round(float(df["Age-adjusted Death Rate"].min()),  2),
        "max_death_rate":  round(float(df["Age-adjusted Death Rate"].max()),  2),
        "year_range":      [int(df["Year"].min()), int(df["Year"].max())],
        "states_covered":  int(df["State"].nunique()),
        "causes_covered":  int(df["Cause Name"].nunique()),
    }


def cmd_summary(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Print aggregate statistics for the dataset (or a filtered subset)."""
    df = apply_filters(df, args)
    print_json(get_summary_data(df))


def cmd_top_causes(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Rank causes of death by total deaths (descending)."""
    df = apply_filters(df, args)
    if df.empty:
        print_json({"error": "No records matched the given filters."})
        return

    ranked = (
        df.groupby("Cause Name")["Deaths"]
          .sum()
          .nlargest(args.n)
          .reset_index()
          .rename(columns={"Deaths": "total_deaths"})
    )
    ranked["total_deaths"] = ranked["total_deaths"].astype(int)
    print_json({"count": len(ranked), "top_causes": ranked.to_dict(orient="records")})


def cmd_top_states(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Rank states by total deaths (descending)."""
    df = apply_filters(df, args)
    if df.empty:
        print_json({"error": "No records matched the given filters."})
        return

    ranked = (
        df.groupby("State")["Deaths"]
          .sum()
          .nlargest(args.n)
          .reset_index()
          .rename(columns={"Deaths": "total_deaths"})
    )
    ranked["total_deaths"] = ranked["total_deaths"].astype(int)
    print_json({"count": len(ranked), "top_states": ranked.to_dict(orient="records")})


def cmd_trend(df: pd.DataFrame, args: argparse.Namespace) -> None:
    """Show annual death totals over time for a cause and/or state."""
    df = apply_filters(df, args)
    if df.empty:
        print_json({"error": "No records matched the given filters."})
        return

    trend = (
        df.groupby("Year")["Deaths"]
          .sum()
          .reset_index()
          .rename(columns={"Deaths": "total_deaths"})
          .sort_values("Year")
    )
    trend["Year"]         = trend["Year"].astype(int)
    trend["total_deaths"] = trend["total_deaths"].astype(int)
    print_json({"count": len(trend), "trend": trend.to_dict(orient="records")})

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="api.py",
        description="Query US mortality data from the command line.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python api.py summary\n"
            "  python api.py summary --state California\n"
            "  python api.py top-causes --n 5 --state Texas\n"
            '  python api.py trend --cause "Heart disease"\n'
            "  python api.py deaths --state Florida --year-start 2010 --limit 10\n"
        ),
    )

    subparsers = parser.add_subparsers(dest="command", metavar="<command>")
    subparsers.required = True

    # Shared filter arguments reused across subcommands
    def add_filters(p: argparse.ArgumentParser, include_limit: bool = True) -> None:
        p.add_argument("--year-start", dest="year_start", type=int, metavar="YEAR",
                       help="Include records from this year (inclusive).")
        p.add_argument("--year-end",   dest="year_end",   type=int, metavar="YEAR",
                       help="Include records up to this year (inclusive).")
        p.add_argument("--state", type=str, metavar="STATE",
                       help="Filter by state name (case-insensitive).")
        p.add_argument("--cause", type=str, metavar="CAUSE",
                       help="Filter by cause of death (case-insensitive).")
        if include_limit:
            p.add_argument("--limit", type=int, default=20, metavar="N",
                           help="Max rows to display (default: 20).")

    # years
    subparsers.add_parser("years",  help="List all distinct years in the dataset.")
    # states
    subparsers.add_parser("states", help="List all distinct states / territories.")
    # causes
    subparsers.add_parser("causes", help="List all distinct cause-of-death labels.")

    # deaths
    p_deaths = subparsers.add_parser("deaths", help="Return raw mortality records (filterable).")
    add_filters(p_deaths)

    # summary
    p_summary = subparsers.add_parser("summary", help="Aggregate statistics (filterable).")
    add_filters(p_summary, include_limit=False)

    # top-causes
    p_topc = subparsers.add_parser("top-causes", help="Causes ranked by total deaths.")
    add_filters(p_topc, include_limit=False)
    p_topc.add_argument("--n", type=int, default=10, metavar="N",
                        help="Number of causes to return (default: 10).")

    # top-states
    p_tops = subparsers.add_parser("top-states", help="States ranked by total deaths.")
    add_filters(p_tops, include_limit=False)
    p_tops.add_argument("--n", type=int, default=15, metavar="N",
                        help="Number of states to return (default: 15).")

    # trend
    p_trend = subparsers.add_parser("trend", help="Annual death totals over time (filterable).")
    add_filters(p_trend, include_limit=False)

    return parser

COMMAND_MAP = {
    "years":      cmd_years,
    "states":     cmd_states,
    "causes":     cmd_causes,
    "deaths":     cmd_deaths,
    "summary":    cmd_summary,
    "top-causes": cmd_top_causes,
    "top-states": cmd_top_states,
    "trend":      cmd_trend,
}

if __name__ == "__main__":
    parser = build_parser()
    args   = parser.parse_args()
    df     = load_data()
    COMMAND_MAP[args.command](df, args)