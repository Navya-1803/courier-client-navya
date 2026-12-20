
import argparse
import logging
import os
import sys

from courier_client.client import FastShipClient
from courier_client.errors import CourierError


logger = logging.getLogger("courier_client.cli")


def configure_logging():
    """Configure safe application logging."""

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def create_parser():
    """Create the command-line argument parser."""

    parser = argparse.ArgumentParser(
        prog="courier",
        description="FastShip Courier Client CLI",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # Track command
    track_parser = subparsers.add_parser(
        "track",
        help="Track a shipment using its AWB",
    )

    track_parser.add_argument(
        "awb",
        help="Shipment AWB number",
    )

    # Cancel command
    cancel_parser = subparsers.add_parser(
        "cancel",
        help="Cancel a shipment",
    )

    cancel_parser.add_argument(
        "awb",
        help="Shipment AWB number",
    )

    # List command
    list_parser = subparsers.add_parser(
        "list",
        help="List shipments",
    )

    list_parser.add_argument(
        "--status",
        default=None,
        help="Filter shipments by status",
    )

    return parser


def main():
    """Execute the requested courier command."""

    configure_logging()

    parser = create_parser()
    args = parser.parse_args()

    token = os.getenv("FASTSHIP_TOKEN")

    if not token:
        print(
            "Error: FASTSHIP_TOKEN environment variable is missing.",
            file=sys.stderr,
        )
        return 1

    try:
        with FastShipClient(token=token) as client:

            if args.command == "track":

                shipment = client.track(args.awb)

                print(
                    f"{shipment.awb} "
                    f"{shipment.status} "
                    f"{shipment.last_event}"
                )

            elif args.command == "cancel":

                client.cancel(args.awb)

                print(
                    f"Shipment {args.awb} cancelled successfully."
                )

            elif args.command == "list":

                shipments = client.iter_shipments(
                    status=args.status,
                )

                for shipment in shipments:
                    print(
                        f"{shipment.awb} {shipment.status}"
                    )

        return 0

    except CourierError as error:

        print(
            f"Error: {error}",
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":
    sys.exit(main())
