HTTP API of the slide deck generator. Every path starts with `/api/v1`.

### Request ID

Every request is associated with a unique request ID. Use the `X-Request-ID` header to identify and trace requests.

- Send `X-Request-ID` to provide your own identifier.
- The server echoes the identifier in the response.
- If omitted or invalid, the server generates a new one.
- Include this ID when reporting issues to help with troubleshooting.


### Errors

All API errors follow a consistent response structure.

| Field | Description |
|---|---|
| `code` | Machine-readable error identifier |
| `message` | Human-readable error message |
| `details` | Additional error context, if available |

**HTTP status codes**

| Status | Description |
|---|---|
| `400` | Invalid request or business rule violation |
| `401` | Authentication required |
| `403` | Insufficient permissions |
| `404` | Requested resource not found |
| `409` | The resource is in a conflicting state |
| `413` | The uploaded file is too large |
| `422` | Request validation failed |
| `500` | Unexpected server error |

Validation errors (`422`) include field-level details in the `details` field. Internal server errors (`500`) return a generic message.
