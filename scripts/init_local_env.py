"""Create a private local configuration once, without printing credentials."""
from pathlib import Path
from secrets import token_urlsafe


def main():
    root = Path(__file__).resolve().parents[1]
    target = root / ".env"
    template = (root / ".env.example").read_text(encoding="utf-8")
    keys = {
        "POSTGRES_PASSWORD", "DJANGO_SECRET_KEY", "JWT_SIGNING_KEY", "ANALYST_TOKEN",
        "FINPAY_SENTINEL_SERVICE_TOKEN", "SENTINEL_FINPAY_SERVICE_TOKEN",
        "LOCAL_CUSTOMER_PASSWORD", "LOCAL_ANALYST_PASSWORD",
        "LOCAL_SOC_ADMIN_PASSWORD", "LOCAL_SYSTEM_ADMIN_PASSWORD",
    }
    values = {key: token_urlsafe(32) for key in keys}
    values["FINPAY_DATABASE_URL"] = (
        f"postgresql://finpay:{values['POSTGRES_PASSWORD']}@127.0.0.1:5433/finpay_customers"
    )
    lines = []
    for line in template.splitlines():
        key = line.partition("=")[0]
        lines.append(f"{key}={values[key]}" if key in values else line)
    try:
        with target.open("x", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
        target.chmod(0o600)
        print("Created private .env for local use. Keep this file out of Git.")
    except FileExistsError:
        print("Existing .env preserved.")


if __name__ == "__main__":
    main()
