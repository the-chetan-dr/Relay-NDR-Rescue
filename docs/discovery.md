# Dellivery | Recovery pilot decision note

**Decision.** Give the Gurugram desk an exception queue. Offer every eligible failed delivery a private conversation promptly, reserve the human team for uncertainty and silence, and count only carrier-acknowledged changes. Measure actual delivery separately.

## People and workflow

The 40-person desk calls spreadsheet rows and reaches about 35% of customers. Delayed calls compete with return processing. Buyers need a trustworthy way to change availability, fix an incomplete address or pay online. Couriers need a single valid instruction per attempt. Brands across a 2,000-client network bear ₹150–200 freight per return. Finance needs an auditable cost per rescue.

About 18% of COD shipments fail the first attempt. The brief gives a 31% pilot RTO baseline. These percentages have different denominators. Confirm the baseline cohort with Ritu before reporting a lift. The supplied 2,000 failures include repeat attempts and cannot establish a fleet-wide return rate.

| Pilot reason | Events | First intervention |
|---|---:|---|
| Unreachable | 757 | Ask for a new day and slot |
| Address | 462 | Collect house/street, landmark and serviceable PIN |
| Future delivery | 270 | Clarify day and time |
| Refused | 266 | Offer return or another attempt without pressure |
| COD not ready | 245 | Offer a carrier-issued prepaid link or a later slot |

## Four-week scorecard

| Signal | Definition and target |
|---|---|
| Outreach | First message within 30 minutes of attempt for every eligible NDR. Audit missed and suppressed separately. Web chat creation is not a read receipt. |
| RTO | Unique returned shipments / mature pilot shipments, below 24% from 31%. Match baseline brand, geography and COD mix. |
| Reattempt success | Delivered on the next run / completed reattempts, above 70%. Pending shipments remain open for measurement. |
| Resolution | Median first contact to acknowledged action under two hours. Report unresolved age and handoff volume alongside it. |
| Unit economics | Channel, compute, telephony and staff costs / incremental delivered rescues. Investigate above ₹10. The console estimates cost per accepted rescue action. |

Keep a brand-stratified business-as-usual holdout. Compare completed cohorts after a fixed delivery window. Join final scans and costs with finance before claiming savings. ₹150–200 applies only to an actually avoided return.

## Scope and controls

Use polling because webhook delivery can drop. Deduplicate NDRs and use stable write keys. A customer must confirm an action. Reattempts are restricted to today through day three in IST, excluding Sundays. A PIN service check cannot verify a house number. Send one reminder after 20 minutes without reply, then hand off after another 30 minutes. STOP suppresses messages immediately, including during handoff.

No refunds, discounts, card collection, cross-city rerouting or delivery guarantees. No hosted model receives chat data. Abuse closes politely. Escalate uncertain cases to the desk. Desk replies use approved multilingual templates or filtered custom text.

**Launch gates.** Confirm the cutoff for same-day runs, opt-in channel ownership, retention window, approved brand scripts and actual delivery feed. Monitor 429s, pending writes and duplicate scans. Pause polling on inconsistent writes. Keep the desk staffed for silent and disputed cases. Deploy to a small consenting cohort first.
