# Assumptions and Ambiguity Analysis

**Project:** AI-Assisted Software Engineering System --- Audit Log
Service\
**Phase:** 2 --- Ambiguity & Assumption Analysis\
**Status:** Proposed decisions; to be reviewed and finalized during
architecture design.

## 1. Purpose

This document records ambiguities identified in the assessment
requirements, clarification questions, working assumptions, and proposed
engineering decisions. It distinguishes requirements explicitly stated
in the assessment from decisions made to make the prototype
implementable.

## 2. Scenario A --- Core Audit Log Service

  -----------------------------------------------------------------------------
  ID                Ambiguity         Clarification     Proposed working
                                      question          assumption / decision
  ----------------- ----------------- ----------------- -----------------------
  AMB-01            Timestamp source  Is the timestamp  Use a server-assigned
                                      supplied by the   event timestamp for the
                                      caller or         prototype. Document
                                      assigned by the   that this is the
                                      service?          selected option
                                                        permitted by the
                                                        assessment.

  AMB-02            Event type format Is `eventType` an Accept a non-empty
                                      enum or an open   string initially;
                                      string?           define validation rules
                                                        and document supported
                                                        examples.

  AMB-03            Payload           What payload      Accept a structured
                    constraints       types and maximum JSON object, validate
                                      sizes are         it, and establish a
                                      allowed?          documented
                                                        application-level size
                                                        limit during design.

  AMB-04            Hash algorithm    Which             Use SHA-256 for the
                                      cryptographic     prototype and document
                                      hash algorithm is the choice.
                                      required?         

  AMB-05            Hashed content    Which fields form Define a deterministic
                                      the record's      canonical
                                      content hash?     representation of the
                                                        event fields, including
                                                        the chosen timestamp,
                                                        before hashing.

  AMB-06            Genesis value     What value        Define and document a
                                      represents the    fixed genesis value.
                                      predecessor of    
                                      the first record? 

  AMB-07            Concurrent writes How are           Use a database
                                      simultaneous      transaction and an
                                      writes serialized explicit
                                      into one chain?   serialization/locking
                                                        strategy so sequence
                                                        assignment and
                                                        predecessor selection
                                                        are atomic. Final
                                                        mechanism is an
                                                        architecture decision.

  AMB-08            Chain scope       Is there one      Start with one global
                                      global chain or   chain for the prototype
                                      separate chains?  unless architecture
                                                        analysis identifies a
                                                        correctness or
                                                        scalability reason to
                                                        change it.

  AMB-09            Verification      Does verification The `/audit/verify`
                    scope             cover the full    endpoint walks the full
                                      chain or a        chain, as specified by
                                      subset?           the assessment.

  AMB-10            Pagination method Is offset or      Select a deterministic
                                      cursor pagination pagination strategy
                                      expected?         during API design;
                                                        ensure stable ordering
                                                        and document
                                                        trade-offs.

  AMB-11            Query ordering    In what order are Return records in a
                                      records returned? deterministic order,
                                                        preferably by chain
                                                        sequence number.

  AMB-12            Tampering cases   Which             Validate detection of
                                      storage-level     content modification
                                      changes must be   and record deletion,
                                      detected?         and report the first
                                                        inconsistency and
                                                        violation type.
  -----------------------------------------------------------------------------

## 3. Scenario B --- Retention, Redaction, and Export

  -----------------------------------------------------------------------
  ID                Ambiguity         Clarification     Proposed working
                                      question          assumption /
                                                        decision
  ----------------- ----------------- ----------------- -----------------
  AMB-13            Retention         What is the       Make the
                    duration          default retention retention window
                                      period?           configurable;
                                                        choose and
                                                        document a
                                                        prototype default
                                                        during
                                                        implementation.

  AMB-14            Archive location  Must archived     Use a clearly
                                      records move to   identifiable
                                      separate storage? archive
                                                        representation
                                                        for the
                                                        prototype;
                                                        document whether
                                                        it remains in the
                                                        same database.

  AMB-15            Soft deletion     What does soft    Preserve the
                    semantics         deletion mean for record and its
                                      querying and      chain metadata;
                                      verification?     mark its
                                                        lifecycle state
                                                        rather than
                                                        physically
                                                        deleting it.

  AMB-16            Archived-chain    How should        Verification must
                    verification      archived records  account for
                                      participate in    legitimate
                                      verification?     archival state
                                                        without treating
                                                        it as tampering.
                                                        Define the exact
                                                        verification
                                                        traversal in
                                                        architecture
                                                        design.

  AMB-17            Redaction scope   Which payload     Support selecting
                                      fields are        specific payload
                                      sensitive?        fields for
                                                        redaction;
                                                        document the
                                                        selection
                                                        mechanism and
                                                        examples.

  AMB-18            Original content  How can a hash be Do not assume
                    unavailable       recomputed after  preserving the
                                      a sensitive value old hash alone
                                      is removed?       proves the
                                                        redacted record's
                                                        current contents.
                                                        Choose a
                                                        verifiable
                                                        redaction design
                                                        before
                                                        implementation.

  AMB-19            Redaction         Which scheme      Evaluate
                    cryptography      preserves         cryptographic
                                      integrity while   commitments and
                                      protecting        other suitable
                                      values?           approaches in
                                                        architecture
                                                        design. Document
                                                        privacy,
                                                        verification,
                                                        key-management,
                                                        and complexity
                                                        trade-offs.

  AMB-20            Export format     What format       Use JSON for the
                                      should the bundle prototype unless
                                      use?              another format is
                                                        justified.

  AMB-21            Export subset     How can a         Include
                    proof             recipient verify  sufficient chain
                                      exported records  metadata and
                                      that are only a   define an
                                      subset of the     independent
                                      chain?            verification
                                                        procedure.

  AMB-22            Bundle tampering  How can bundle    Include
                                      modification be   verifiable
                                      detected?         integrity
                                                        metadata and
                                                        document the
                                                        trust assumptions
                                                        and limitations
                                                        of the export
                                                        format.
  -----------------------------------------------------------------------

## 4. Scenario C --- Compliance Reporting

The assessment's starting statement is: **"Regulators need to be able to
audit access to client account data."**

  -------------------------------------------------------------------------
  ID                Ambiguity         Clarification     Proposed working
                                      question          assumption /
                                                        decision
  ----------------- ----------------- ----------------- -------------------
  AMB-23            Meaning of access Which actions     Treat account
                                      count as access:  access as
                                      view, search,     explicitly recorded
                                      download, update, audit events;
                                      or all of these?  define the
                                                        prototype event
                                                        types.

  AMB-24            Actor identity    What identifies   Require an actor
                                      the person or     identifier on each
                                      service accessing relevant event.
                                      the account?      

  AMB-25            Account identity  How is the client Represent the
                                      account           account as a
                                      represented?      resource with
                                                        resource type and
                                                        resource ID.

  AMB-26            Reporting period  What time range   Support a
                                      do regulators     caller-specified
                                      need?             time range.

  AMB-27            Report contents   Which fields must Include actor,
                                      appear in the     account/resource,
                                      report?           event type,
                                                        timestamp, and
                                                        relevant permitted
                                                        event details.

  AMB-28            Report filters    Which filters are Support
                                      needed?           account/resource,
                                                        actor, and
                                                        time-range filters
                                                        in the prototype.

  AMB-29            Regulatory        Which             No specific
                    framework         jurisdiction or   regulation is named
                                      regulation        in the assessment;
                                      applies?          do not claim
                                                        regulatory
                                                        certification or
                                                        compliance with an
                                                        unnamed framework.

  AMB-30            Report delivery   How do regulators Provide an
                    and access        authenticate and  API/reporting
                                      receive reports?  capability in the
                                                        prototype; external
                                                        regulator identity
                                                        integration is
                                                        outside the initial
                                                        scope unless later
                                                        required.
  -------------------------------------------------------------------------

## 5. Working Clarified Requirement for Scenario C

A compliance reporting capability shall allow a reviewer to retrieve
audit records associated with access to client account data. Each
relevant record should identify the actor, client account resource,
event type, timestamp, and relevant event details. Reports should
support filtering by account, actor, and time range. The underlying
audit records must retain their tamper-evident integrity.

This is a working interpretation for the prototype, not wording supplied
verbatim by the assessment.

## 6. Assumptions and Scope Boundaries

1.  Account-access activity is recorded by the system as audit events.
2.  Relevant events include an actor identifier and account resource
    identifier.
3.  The service assigns timestamps.
4.  The prototype exposes report retrieval through an API.
5.  No specific regulatory framework or certification is assumed.
6.  Authentication, authorization/RBAC, user registration, frontend UI,
    email notifications, and external banking/regulator integrations are
    not explicit requirements in the assessment and are not part of the
    initial mandatory scope. They may be considered separately as
    optional enhancements.
7.  Technical choices that affect integrity---especially concurrency,
    redaction, archive verification, and export verification---must be
    finalized through architecture analysis and tests, not treated as
    settled merely because they appear here as proposals.

## 7. Decisions Requiring Architecture Review

-   Atomic sequence assignment and chain append under concurrent writes.
-   Canonical serialization and exact fields included in the hash.
-   Global chain versus partitioned chains.
-   Archive-aware verification semantics.
-   Cryptographic redaction scheme and verification model.
-   Independent verification of exported subsets.
-   Pagination strategy and stable ordering.

## 8. Traceability

Each ambiguity/decision ID should be referenced from the architecture
decision record, implementation task, tests, and relevant documentation
when implemented. Update this document if a proposed assumption changes,
including the reason and impact.
