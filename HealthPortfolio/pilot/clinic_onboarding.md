# Setting up a clinic

1. **Agree the pilot** with the clinic's medical director: dates, the departments taking part (start with one OPD), who the clinic admin is.
2. **Check the clinic is real**: its registration and its Health Facility Registry (HFR) ID on facility.abdm.gov.in.
3. **Add the clinic** (operator, on the server):
   `python add_hospital.py "Clinic name" City admin_username "Admin Name" --hfr IN2910000123`
   Give the printed Hospital Code and temporary password to the admin **in person**.
4. **Admin's first login** (`/hospital/login`): choose a password, set up two-step sign-in with an authenticator app, accept the hospital terms.
5. **Add staff** (admin → Staff): one account per person, with the right role:
   - **Desk**: finds patients and sends requests, never sees records.
   - **Nurse**: sees approved records, writes down history.
   - **Doctor**: also signs visit records and can start emergency access.
   Add each doctor's medical council registration number and HPR ID.
6. **Train** (30 minutes): the staff quick guide, one practice run with a demo patient on the test site, and the emergency access rules.
7. **Start**: leaflets in the waiting room, the consent script at the desk. The admin checks *Reviews and log* and *Pilot measures* every week.
8. **When someone leaves the clinic**: the admin switches their account off the same day.
