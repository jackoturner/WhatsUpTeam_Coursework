# Demo accounts and sign-in details

Open [What's Up Teams](http://localhost:3000/login). All active accounts below
use the development password **`password`**. These accounts and their data are
synthetic and intended for the local coursework environment.

## Northbridge Capital Ltd

| Email address | Role | Sample activity |
|---|---|---|
| `daniel.reed@northbridge.test` | Employee | Recent chats with Hannah, Priya and Marcus, plus Northbridge Core Team and Q4 Security Review |
| `hannah.chen@northbridge.test` | Employee | Restricted direct chat with Daniel, an onboarding attachment and a joiner handover with Claire |
| `priya.nair@northbridge.test` | Employee | Vendor onboarding chat with Daniel |
| `marcus.patel@northbridge.test` | Group manager | Supplier review chat with Daniel and group membership management |
| `claire.bennett@northbridge.test` | Organisation administrator | Joiner handover, user management and group manager assignments |
| `isha.malik@northbridge.test` | Security reviewer | Sample message report and audit events |
| `elliot.shaw@northbridge.test` | User administrator | Employee invitations and account status |
| `oliver.ward@northbridge.test` | Inactive employee | Disabled account for testing account status |

## Vanguard Legal LLP

| Email address | Role | Sample activity |
|---|---|---|
| `elena.rossi@vanguard.test` | Employee | Recent chats with Maya and James, plus Matter Operations and the private merger group |
| `maya.desai@vanguard.test` | Employee | Client intake chat and matter handover |
| `james.okafor@vanguard.test` | Employee | Courier coordination chat and matter handover |
| `sofia.martin@vanguard.test` | Group manager | Matter Operations and an archive permissions chat with David |
| `david.kim@vanguard.test` | Organisation administrator | User management, archive permissions and the private merger brief |
| `morgan.ellis@vanguard.test` | Security reviewer | Vanguard message reports and audit events |

## Harbour Health Systems

| Email address | Role | Sample activity |
|---|---|---|
| `amina.yusuf@harbour.test` | Employee | Recent chats with Leo and Nina, both Harbour groups and the desk checklist |
| `leo.brooks@harbour.test` | Employee | Service desk phone handover chat and Harbour Service Desk |
| `nina.shah@harbour.test` | Employee | Visitor passes chat and Harbour Facilities Handover |
| `sam.irvine@harbour.test` | Group manager | Both Harbour groups and a training accounts chat with Rachel |
| `rachel.tan@harbour.test` | Organisation administrator | User management, training accounts and Harbour Service Desk |
| `naomi.gray@harbour.test` | Security reviewer | Harbour message reports and audit events |

## Where to start

- **Recent chats.** Sign in as Daniel, Elena or Amina to see multiple direct chats and seeded groups.
- **Private conversation membership.** Daniel and Hannah are the only members of their restricted direct chat. Priya is a member of the same organisation.
- **Group permission checks.** Use the groups below to verify both membership and same-organisation exclusion. Claire and Rachel can edit groups in their organisations from **Groups** and can open chats for the groups they belong to.
- **External requests.** Enable external access for both participating organisations first. Then start in **Messages → New message**. The sample addresses are `daniel.reed@northbridge.test`, `elena.rossi@vanguard.test` and `amina.yusuf@harbour.test` when those three domains are configured. [External messaging setup](../application/README.md#external-messaging)
- **Reloading fixtures.** Run the development seeder to add missing records to an existing local database. [Database and sample data](../database/README.md#sample-accounts-and-records)

| Group | Joined demo accounts | Same-organisation account outside the group |
|---|---|---|
| Northbridge Vendor Onboarding | Daniel, Priya, Marcus | Hannah, Claire |
| Northbridge Treasury Handover | Hannah, Claire | Daniel, Priya, Marcus |
| Vanguard M&A Confidential | Elena, David | Maya, James, Sofia |
| Harbour Facilities Handover | Amina, Nina, Sam | Leo, Rachel |

## Test with a phone authenticator

1. Run the development stack with `npm run dev`. It prepares the local
   encryption key. MFA is required for employees and privileged accounts.
2. Sign in as `claire.bennett@northbridge.test`. On first sign-in, continue to
   authenticator setup and scan the QR code in an authenticator app. In
   Microsoft Authenticator, choose **Add account → Other account**.
   [Microsoft Authenticator setup](https://support.microsoft.com/en-us/authenticator/how-to-add-your-accounts-to-microsoft-authenticator)
3. Enter the current six-digit code. Sign out, enter the demo credentials,
   and check that the authenticator prompt
   only appears after the password is accepted.

To test lost access, sign in as an authorised administrator and issue a reset
for a test employee with a reachable work inbox. Complete the reset and enrol a
fresh authenticator. Registration and administrator-issued recovery links use
an SMTP relay. [Deployment guide](../deployment/README.md)
