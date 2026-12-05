# Compliance Reporting — Client Account Access

## 1. Business Requirement

**Original requirement:**

"Regulators need to be able to audit access to client account data."

The requirement is interpreted as providing a report that identifies who accessed client account resources, which account was accessed, when the access occurred, and whether the attempt succeeded or was denied.

## 2. Requirement Clarification and Assumptions

The original requirement does not explicitly define the following details. These assumptions are used for this implementation:

| Area | Assumption |
|---|---|
| Client account data | Resources with resource types `account`, `client_account`, or `customer_account` |
| Access operations | Events containing access, view, or read-related event keywords |
| Actors | Identified by `actorId` |
| Account identification | Identified by `resourceId` |
| Successful access | Explicit success, allowed, approved, or completed outcome |
| Denied access | Explicit denied, failed, rejected, unauthorized, or forbidden outcome |
| Unknown outcome | Events without a recognizable success or denial result |
| Reporting period | Optional start and end timestamps |
| Report pagination | Limit and offset |

These are implementation assumptions, not confirmed regulatory definitions.

## 3. Scope

### Included

- Identify client account access events.
- Generate account access reports.
- Filter by actor ID.
- Filter by resource ID.
- Filter by event type.
- Filter by date and time range.
- Classify successful, denied, and unknown outcomes.
- Provide summary counts.
- Support pagination.
- Avoid exposing original event payloads in report responses.

### Excluded

- Regulator authentication and authorization.
- External identity verification.
- Legal or regulatory certification.
- Automated regulatory submission.
- Integration with external compliance platforms.
- Organization-specific regulatory retention requirements.

## 4. Technical Design

The compliance reporting implementation uses the existing audit event records.

### Processing flow

1. Receive report filters through the API.
2. Query audit events using the supplied database filters.
3. Identify account-related resources.
4. Identify access-related event types.
5. Determine the outcome using event type and structured payload status fields.
6. Apply the optional outcome filter.
7. Calculate report summary statistics.
8. Apply pagination.
9. Return the compliance report.

### Outcome classification

| Condition | Outcome |
|---|---|
| Event indicates denied or failed access | DENIED |
| Payload status indicates denied or forbidden | DENIED |
| Payload status indicates success or allowed | SUCCESS |
| No recognizable outcome | UNKNOWN |

Unknown outcomes are not automatically treated as successful access.

## 5. API Specification

### Endpoint

`GET /api/v1/compliance/reports/access`

### Query Parameters

| Parameter | Required | Description |
|---|---|---|
| from | No | Start timestamp |
| to | No | End timestamp |
| actorId | No | Filter by actor |
| resourceId | No | Filter by account/resource |
| eventType | No | Filter by event type |
| status | No | SUCCESS, DENIED, or UNKNOWN |
| limit | No | Maximum records returned; default 100, maximum 500 |
| offset | No | Pagination offset |

### Example Request

`GET /api/v1/compliance/reports/access?actorId=user_101&status=DENIED`

### Example Response Structure

```json
{
  "reportType": "CLIENT_ACCOUNT_ACCESS",
  "generatedAt": "2026-12-05T04:00:00Z",
  "filters": {
    "actorId": "user_101",
    "resourceId": null,
    "eventType": null,
    "status": "DENIED"
  },
  "summary": {
    "totalAttempts": 1,
    "successfulAttempts": 0,
    "deniedAttempts": 1,
    "unknownOutcomes": 0
  },
  "records": [
    {
      "sequenceNumber": 1,
      "eventType": "ACCOUNT_ACCESS_DENIED",
      "actorId": "user_101",
      "resourceType": "account",
      "resourceId": "ACC-1001",
      "eventTimestamp": "2026-12-05T03:00:00Z",
      "outcome": "DENIED"
    }
  ],
  "limit": 100,
  "offset": 0
}
```

The example is illustrative; timestamps and identifiers will depend on actual stored events.

## 6. Security and Privacy Considerations

- Report responses do not include original event payloads.
- Existing audit records remain unchanged.
- The reporting service does not modify hash-chain records.
- Regulator access authorization is not implemented.
- Production deployment must enforce authentication, role-based authorization, and appropriate access logging for report generation.

## 7. Performance Considerations

The current implementation retrieves database-filtered candidate events and performs account-event classification and outcome classification in application code.

For larger datasets, consider:

- Database-level event classification.
- Dedicated indexes for reporting filters.
- Date-partitioned audit event storage.
- Precomputed compliance summaries.
- Asynchronous report generation for large exports.

The current implementation is suitable as a functional prototype, but large-scale performance must be benchmarked.

## 8. Limitations and Future Improvements

1. Account resource types are based on explicit assumptions.
2. Access event identification uses event-name keywords.
3. Outcome classification depends on recognized event names and payload fields.
4. The system cannot independently prove that an actor represents a particular real-world person.
5. Regulator authentication and authorization are not included.
6. The implementation does not claim legal or regulatory compliance certification.
7. Reporting currently performs application-level classification, which may require optimization at scale.

Future improvements should include a formally agreed event taxonomy, explicit outcome schema, regulator-specific authorization, report signing, and scalable reporting infrastructure.

## 9. Conclusion

The Compliance Reporting module provides a functional implementation of the ambiguous requirement to audit access to client account data.

It provides actor-level and resource-level visibility, timestamps, access outcomes, date filtering, summary statistics, and pagination while preserving the existing append-only audit records and hash-chain design.