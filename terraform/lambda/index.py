"""CloudPilot Lambda handler.

A minimal Python 3.12 handler for API Gateway HTTP API (payload v2.0).
Returns HTTP 200 with a JSON body.
"""

import json


def handler(event, context):
    """Handle an API Gateway HTTP API request and return a 200 response."""
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({"message": "Hello from CloudPilot"}),
    }
