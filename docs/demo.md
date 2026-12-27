# Relay | Three-minute demo script

Use Demo mode and synthetic data. Each section takes about 7.5 seconds. In a live demo choose dates that avoid Sunday.

**0:00 · The recovery desk**  
Every failed delivery gives the desk a choice. What should happen next?

**0:07 · Triage**  
Priority uses failure reason, repeat attempts, time and review flags.

**0:15 · Disputed attempts**  
A disputed attempt goes to a person. The flag records a claim, not proof of misconduct.

**0:22 · Human takeover**  
While the desk handles a case, the agent pauses. Staff can send a reviewed reply.

**0:30 · Rescheduling**  
An unreachable customer can choose another day within the three-day window.

**0:37 · Customer chat**  
The customer asks in Hinglish for tomorrow evening. Relay reads the date back.

**0:45 · Corrections**  
The customer changes the slot. The previous choice is replaced before booking.

**0:52 · Confirmation**  
The customer approves the revised slot. The agent records the accepted request.

**1:00 · Audit trail**  
The timeline links customer turns to the requested action and its acknowledgement.

**1:07 · Address repair**  
An unsupported PIN blocks the update. The customer only needs to correct the PIN.

**1:15 · Address confirmation**  
Relay keeps the original house number and landmark and asks for confirmation.

**1:22 · Address updated**  
The desk can inspect the PIN check and the accepted address change.

**1:30 · Financial safeguards**  
The agent refuses a discount request. It cannot change the order price.

**1:37 · Prepaid switch**  
The carrier is asked to issue the link. A requested link does not prove payment.

**1:45 · Ambiguous intent**  
“Send” followed by “yes” cannot return a parcel. The customer must make a clear choice.

**1:52 · Opt-out**  
STOP suppresses further messages, including reminders.

**2:00 · Activity**  
Operators can inspect the latest event on each shipment and open its full record.

**2:07 · Operations metrics**  
Track replies, accepted actions and time to resolution for the selected data source.

**2:15 · Business impact**  
Potential freight savings assume each recovery prevents a return. Final scans are still needed.

**2:22 · Performance**  
Compare recovery by brand and language. Export a CSV without customer transcripts.

**2:30 · Provider setup**  
The web desk works independently. Gemini, Telegram and voice are optional integrations.

**2:37 · Shift handover**  
The same queue works in dark mode. The next operator can see every pending decision.

**2:45 · Write safety**  
In a separate PostgreSQL test, 20 simultaneous confirmations produced 10 actions for 10 cases.

**2:52 · Relay  •  Dellivery NDR Rescue**  
One confirmed action per attempt, with a clear record for the team.