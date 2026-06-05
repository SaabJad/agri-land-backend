import json


def get_plot_context(plot_id):
    from pathlib import Path
    base_dir = Path(__file__).resolve().parents[1]
    context_path = base_dir / "mock_data" / "plot_context.json"
    
    try:
        with open(context_path, "r") as f:
            data = json.load(f)
        return data.get(plot_id, {})
    except FileNotFoundError:
        return {"plot_id": plot_id, "note": "Context file not found"}