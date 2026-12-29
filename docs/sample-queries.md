# Verified sample queries

Baseline outputs captured from the local `POST /ask` API against the original Nimbus fixtures.

## What is our refund policy?

```json
{
  "answer": "Customers may request a refund within 14 days of delivery. Items must be unused and in original packaging. Perishable goods and gift cards are not refundable. Processing Approved refunds are paid to the original payment method within 7 working days. Restocking fee: none.",
  "sources": [
    "Refund_Policy.pdf"
  ]
}
```

## What are our company policies on compliance?

```json
{
  "answer": "Compliance Policy: Gifts Employees must declare any gift worth more than INR 2,000 within 5 working days. Data retention Customer invoices are retained for 8 years. CCTV footage is retained for 30 days. Reporting Report suspected violations to the Compliance Officer or the anonymous ethics mailbox. Retaliation is prohibited. Training All staff complete compliance training every year by 30 June.",
  "sources": [
    "Compliance_Policy"
  ]
}
```

## How many earned leaves does an intern get?

```json
{
  "answer": "6",
  "sources": [
    "Leave_Policy"
  ]
}
```

## When are supplier deliveries?

```json
{
  "answer": "Every Tuesday and Friday",
  "sources": [
    "Supplier_Email.txt"
  ]
}
```

## What is the CEO's salary?

```json
{
  "answer": "I couldn't find that in the indexed documents.",
  "sources": []
}
```

## What is our stock option policy?

```json
{
  "answer": "I couldn't find that in the indexed documents.",
  "sources": []
}
```

## ZIP sync-change check

In a temporary copy of the local index, a Drive fixture adapter supplied the ZIP's replacement refund PDF under the same file ID, exposed the security SOP under its new name, and omitted the Leave Policy. The sync rebuilt the index with one new embedding. The refund answer changed from 14 days to 10 days and still cited `Refund_Policy.pdf`. The renamed SOP appeared in index metadata and the deleted Leave Policy did not.

### Live Google Drive verification

After applying all three ZIP changes to the Drive folder, we ran the sync and
question handlers from the Mac terminal using the authorized Drive connector.

| Check | Live result |
|---|---|
| Updated refund PDF | `Policies/Refund_Policy.pdf` saved under the original Drive file ID |
| Renamed SOP | `SOPs/SOP-SEC-014.txt` saved |
| Trashed Leave Policy | `HR/Leave_Policy` removed from the local snapshot |
| Refund question | 10 days from delivery, cited as `Refund_Policy.pdf` |

The baseline examples above were recorded before the Drive changes.
