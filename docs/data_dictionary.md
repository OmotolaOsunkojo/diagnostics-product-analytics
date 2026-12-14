# Data dictionary

All data is **simulated** by `src/generate_data.py` (fixed random seed). It describes
*Lagoon Diagnostics*, a fictional diagnostics chain in Lagos, Ibadan and Enugu,
from June 2023 to December 2024. No real patient or company data is used.

| Table | One row per | Key columns |
|---|---|---|
| `tests` | Test or package on the menu | `test_id`, `category` (Pathology, Radiology, Cardiology, Package), `price_ngn`, `requires_fasting` |
| `patients` | Patient | `patient_id`, `segment` (acute, chronic, wellness, travel), `age_band`, `city`, `hmo_member` |
| `web_sessions` | Website visit | `session_id`, `device_id`, `started_at`, `device_type`, `traffic_source`, `patient_id` (if the device ever booked) |
| `web_events` | Tracked website event | `event_name`, `event_time`, `session_id`, `device_id`, `test_id`, `variant` |
| `experiment_assignments` | Device in the checkout A/B test | `experiment`, `device_id`, `variant` (control, variant), `assigned_at` |
| `bookings` | Booking (any channel) | `booking_id`, `patient_id`, `channel` (web, whatsapp, phone, walk_in), `booked_at`, `appointment_at`, `service_type` (in_clinic, home_collection), `payment_method`, `status` (attended, no_show, cancelled), `fasting_required`, `reminder_sent`, `fasting_failed`, `total_ngn` |
| `booking_items` | Test within a booking | `booking_id`, `test_id`, `price_ngn` |
| `home_collections` | Home sample collection visit | `booking_id`, `home_zone`, `dispatch_model` (first_come_first_served, zone_batch), `dispatch_to_arrival_min`, `on_time` (arrived within 110 minutes) |
| `results` | Released result | `booking_id`, `released_at`, `delivery_channel` (portal, whatsapp_link, email, hard_copy), `first_accessed_at` |

## Website events (`web_events.event_name`)

Funnel order:

1. `session_started`
2. `test_viewed`
3. `added_to_cart`
4. `checkout_started` (carries the A/B `variant`)
5. `booking_completed`

Also tracked: `payment_failed`, and `whatsapp_button_clicked` (only on the new checkout).

`variant` values on `checkout_started`:

| Value | Meaning |
|---|---|
| `pre_test` | Before the experiment: old checkout (pay upfront, account required) |
| `control` / `variant` | During the A/B test, 2024-03-01 to 2024-04-14 |
| `rolled_out` | After 2024-04-15: new checkout for everyone |

## Product and operations changes in the timeline

| Date | Change |
|---|---|
| 2024-03-01 | Checkout A/B test starts: guest checkout, pay-at-clinic option, WhatsApp button on the cart page |
| 2024-04-15 | New checkout rolled out to all users |
| 2024-06-01 | Automated WhatsApp/SMS pre-test preparation reminders (24h and 12h before) |
| 2024-08-01 | Zone-based batch scheduling and standby phlebotomists for Lagos Island home collection |

## Realistic complications built in (things a good analyst should notice)

- Pay-at-clinic bookings have **more no-shows** than prepaid ones. The checkout change raised bookings, but not all of them turn into visits.
- Fasting failures were **already slowly improving** before reminders launched, so a simple before/after comparison slightly overstates the reminder effect.
- December has fewer website visits and more no-shows (holiday season).
- Travel PCR tests fade out during 2023, as COVID travel testing requirements ended.
