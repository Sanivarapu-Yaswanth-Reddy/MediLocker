# MediLocker: one-page staff guide

**Log in:** `/hospital/login` → Hospital Code, your username and password → the 6-digit code from your authenticator app.
Never share your account or codes. You are logged out after 30 minutes without activity.

**At the desk (any role)**
1. Ask for the patient's **MediLocker number** or card (scan the QR code). A typing mistake is caught by the check digit.
2. Check the masked name, sex and age match the person in front of you.
3. Send a **request**: the purpose and only the sections the visit needs.
4. The patient approves in their app, or reads you the **6-digit code** from their email: type it in. Nothing opens without one of these.

**In the consultation (nurse, doctor)**
- Open the approved sections. Every opening is shown to the patient.
- **Lab results** have trend lines. If an existing result means you don't need to repeat a test, press **"Used, no repeat test"**: this is how the pilot counts tests saved.
- Write down what the patient or a relative tells you under **History told in person**, with who said it. Doctors can mark it verified.
- **Doctors** add a **visit record** (diagnosis with its ICD-10 code, treatment, follow-up). It is signed: later changes show.
- **Download for your system (FHIR)** gives the approved parts as a standard file for the clinic's software.

**Private records:** you see them only if the patient ticked "also show records I marked private". Don't ask them to do it unless it matters for care.

**Emergency access (doctors only):** only when the patient can't answer and the information is needed now.
Write the real reason; a second staff member confirms with their password and code. You get the emergency summary only, for 4 hours.
The patient, their guardians and your admin are told. Misuse is a disciplinary matter.

**Problems:** a patient can't approve → they can read the emailed code; no email → ask a guardian; the system is down → use the clinic's usual paper process.
