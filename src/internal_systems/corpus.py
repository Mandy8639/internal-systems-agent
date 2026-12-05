"""The internal-operations knowledge corpus for the RAG workflow.

A small synthetic corpus of Harbor & Finch internal-ops documents —
policies, runbooks and tool docs — written so every factual claim sits
in its own sentence and can be cited verbatim. The RAG workflow
(``rag.py``) answers only from these documents and abstains when no
document supports an answer. Everything here is synthetic and stated
as such, like the rest of this repo.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    team: str
    updated_days: int  # days since last update; lower is fresher
    text: str

    def sentences(self) -> list[str]:
        parts = [s.strip() for s in self.text.replace("\n", " ").split(". ")]
        out = []
        for part in parts:
            part = part.strip()
            if not part:
                continue
            out.append(part if part.endswith(".") else part + ".")
        return out


DOCUMENTS: tuple[Document, ...] = (
    Document(
        id="DOC-VPN",
        title="VPN Access Policy",
        team="IT",
        updated_days=12,
        text=(
            "All remote access to internal systems goes through the company VPN. "
            "VPN accounts are provisioned automatically on an employee's first day. "
            "The VPN session timeout is 12 hours, after which the user must sign in again. "
            "Split tunneling is disabled for all VPN connections. "
            "Questions about VPN access go to the IT helpdesk."
        ),
    ),
    Document(
        id="DOC-MFA",
        title="Password Reset and MFA Guide",
        team="IT",
        updated_days=5,
        text=(
            "Employees reset a forgotten password from the single sign-on portal. "
            "Password resets require MFA confirmation in the authenticator app. "
            "A locked account unlocks automatically after 30 minutes. "
            "The helpdesk can force an unlock after verifying two forms of identity. "
            "Passwords must be at least 14 characters and include a number."
        ),
    ),
    Document(
        id="DOC-LAPTOP",
        title="Laptop Refresh Policy",
        team="IT",
        updated_days=30,
        text=(
            "Employees are eligible for a laptop refresh every 36 months. "
            "A refresh request is filed as an IT ticket with the current asset tag. "
            "The standard replacement model is a 14 inch laptop with 32 GB of memory. "
            "Old laptops are returned to IT for certified data wiping within 10 business days."
        ),
    ),
    Document(
        id="DOC-EXPENSE",
        title="Expense Policy",
        team="Finance",
        updated_days=20,
        text=(
            "Expense reports are due within 30 days of the purchase date. "
            "Purchases over 75 dollars require an itemized receipt. "
            "Manager approval is required for any single expense over 500 dollars. "
            "Reimbursements are paid with the second payroll run of each month. "
            "Alcohol is never a reimbursable expense."
        ),
    ),
    Document(
        id="DOC-ONBOARD",
        title="New Hire Account Setup Runbook",
        team="People",
        updated_days=8,
        text=(
            "IT creates new hire accounts three business days before the start date. "
            "The hiring manager confirms the new hire's role and team in the HR system. "
            "A laptop ships to the new hire two business days before the start date. "
            "The new hire receives login instructions by personal email on the Friday "
            "before starting. "
            "Access to production systems is granted only after security training is complete."
        ),
    ),
    Document(
        id="DOC-INCIDENT",
        title="Incident Escalation Runbook",
        team="Operations",
        updated_days=3,
        text=(
            "A severity 1 incident pages the on-call engineer immediately. "
            "The incident commander opens a bridge call within 15 minutes of a severity 1 page. "
            "Status updates are posted to the incident channel every 30 minutes. "
            "A severity 2 incident is acknowledged within one business hour. "
            "Every severity 1 incident gets a written postmortem within five business days."
        ),
    ),
    Document(
        id="DOC-RETENTION",
        title="Data Retention Policy",
        team="Operations",
        updated_days=45,
        text=(
            "Customer support tickets are retained for seven years. "
            "Application logs are retained for 90 days in hot storage. "
            "Backups are kept for 35 days and then permanently deleted. "
            "Employee chat messages are retained for one year. "
            "Legal holds override every retention schedule in this policy."
        ),
    ),
    Document(
        id="DOC-VENDOR",
        title="Vendor Access Procedure",
        team="Operations",
        updated_days=15,
        text=(
            "Vendor accounts expire automatically after 30 days. "
            "A vendor account requires a named internal sponsor. "
            "Vendors never receive access to production databases. "
            "Vendor access reviews happen every quarter with the sponsor present. "
            "Expired vendor accounts are deleted, not merely disabled."
        ),
    ),
    Document(
        id="DOC-TRAVEL",
        title="Business Travel Policy",
        team="Finance",
        updated_days=25,
        text=(
            "Flights are booked at least 14 days before departure when possible. "
            "Employees book economy class for flights under six hours. "
            "Hotel stays are capped at 250 dollars per night before taxes. "
            "A rental car requires director approval in advance. "
            "Travel changes are made through the travel desk, not the airline."
        ),
    ),
    Document(
        id="DOC-PAYROLL",
        title="Payroll Calendar and Corrections",
        team="People",
        updated_days=10,
        text=(
            "Payroll runs on the 15th and the last day of each month. "
            "Timesheets must be submitted two business days before each payroll run. "
            "A payroll correction is filed through the HR portal with the pay date in question. "
            "Corrections appear in the next payroll run after approval. "
            "Direct deposit changes take effect one full pay cycle after submission."
        ),
    ),
    Document(
        id="DOC-SECTRAIN",
        title="Security Training Requirements",
        team="People",
        updated_days=18,
        text=(
            "Security training is assigned on an employee's first day. "
            "The annual security refresher is due every January. "
            "Production access is suspended when security training is overdue by more "
            "than 14 days. "
            "The phishing simulation runs once per quarter. "
            "Training completion is tracked in the learning system by the People team."
        ),
    ),
    Document(
        id="DOC-RELEASE",
        title="Release and Code Freeze Process",
        team="Operations",
        updated_days=6,
        text=(
            "Production releases ship on Tuesdays and Thursdays. "
            "A code freeze begins at noon on the day before a release. "
            "Hotfixes during a freeze require approval from the release manager. "
            "Every release requires a rollback plan written before the freeze. "
            "Release notes are published to the engineering channel after deployment."
        ),
    ),
    Document(
        id="DOC-HELPDESK",
        title="IT Helpdesk Hours and Channels",
        team="IT",
        updated_days=2,
        text=(
            "The IT helpdesk hours are 8 in the morning to 6 in the evening Eastern. "
            "Urgent issues are reported in the it-urgent chat channel. "
            "Non-urgent requests are filed as tickets in the service portal. "
            "The helpdesk response target is four business hours for a first reply. "
            "Weekend coverage is on-call only for severity 1 incidents."
        ),
    ),
    Document(
        id="DOC-CLOUDCOST",
        title="Cloud Cost Policy",
        team="Finance",
        updated_days=22,
        text=(
            "Development cloud resources are shut down automatically at night. "
            "Any new cloud service requires a cost estimate approved by Finance. "
            "Unused storage volumes are deleted after 30 days without an owner tag. "
            "The monthly cloud cost report is reviewed by Finance on the first Monday. "
            "GPU instances require a written justification renewed every 90 days."
        ),
    ),
)

CORPUS_BY_ID: dict[str, Document] = {doc.id: doc for doc in DOCUMENTS}
