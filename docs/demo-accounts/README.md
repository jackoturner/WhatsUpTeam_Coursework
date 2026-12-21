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
| `claire.bennett@northbridge.test` | Organisation administrator | Joiner handover, user management and the sample message report |
| `oliver.ward@northbridge.test` | Inactive employee | Disabled account for testing account status |

## Vanguard Legal LLP

| Email address | Role | Sample activity |
|---|---|---|
| `elena.rossi@vanguard.test` | Employee | Recent chats with Maya and James, plus Matter Operations and the private merger group |
| `maya.desai@vanguard.test` | Employee | Client intake chat and matter handover |
| `james.okafor@vanguard.test` | Employee | Courier coordination chat and matter handover |
| `sofia.martin@vanguard.test` | Group manager | Matter Operations and an archive permissions chat with David |
| `david.kim@vanguard.test` | Organisation administrator | User management, archive permissions and the private merger brief |

## Harbour Health Systems

| Email address | Role | Sample activity |
|---|---|---|
| `amina.yusuf@harbour.test` | Employee | Recent chats with Leo and Nina, both Harbour groups and the desk checklist |
| `leo.brooks@harbour.test` | Employee | Service desk phone handover chat and Harbour Service Desk |
| `nina.shah@harbour.test` | Employee | Visitor passes chat and Harbour Facilities Handover |
| `sam.irvine@harbour.test` | Group manager | Both Harbour groups and a training accounts chat with Rachel |
| `rachel.tan@harbour.test` | Organisation administrator | User management, training accounts and Harbour Service Desk |

## Where to start

- **Recent chats.** Sign in as Daniel, Elena or Amina to see multiple direct chats and seeded groups.
- **Private conversation membership.** Daniel and Hannah are the only members of their restricted direct chat. Priya is a member of the same organisation.
- **External requests.** Start in **Messages → New message**. The sample addresses are `daniel.reed@northbridge.test`, `elena.rossi@vanguard.test` and `amina.yusuf@harbour.test` when those three domains are configured. Review incoming and sent requests in **Message requests**. [External messaging setup](../application/README.md#external-messaging)
- **Reloading fixtures.** Run the development seeder to add missing records to an existing local database. [Database and sample data](../database/README.md#sample-accounts-and-records)
