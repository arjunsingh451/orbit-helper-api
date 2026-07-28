# External dependencies
import json
from pathlib import Path

# Internal dependencies
from app.main import app

OUTPUT_PATH = Path(__file__).parent.parent / "openapi.json"


def main() -> None:
    OUTPUT_PATH.write_text(
        json.dumps(app.openapi(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote OpenAPI spec -> {OUTPUT_PATH.resolve()}")


if __name__ == "__main__":
    main()
