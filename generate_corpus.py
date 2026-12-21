"""Generates 36 synthetic enterprise documents for Indore Electronics Store.

Covers Customers (12), Products (12), and Orders (12) across .pdf, .docx, and .txt formats,
intentionally including:
  - 2 exact duplicate files (same SHA-256)
  - 4 version-conflict pairs (v1.0 outdated vs v2.0 active)
  - Multi-page PDFs with repeating headers/footers
  - DOCX files containing structured pricing/warranty/shipping tables
"""

import os
import pymupdf
from docx import Document as DocxDocument

REPO_DIR = os.path.dirname(os.path.abspath(__file__))
DOCS_DIR = os.path.join(REPO_DIR, "data", "docs")


def save_txt(name: str, text: str):
    with open(os.path.join(DOCS_DIR, name), "w", encoding="utf-8") as f:
        f.write(text.strip() + "\n")


def save_docx(name: str, title: str, paragraphs, table_rows=None):
    d = DocxDocument()
    d.add_heading(title, level=1)
    for p in paragraphs:
        d.add_paragraph(p)
    if table_rows:
        tbl = d.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_i, row in enumerate(table_rows):
            for c_i, val in enumerate(row):
                tbl.cell(r_i, c_i).text = str(val)
    d.save(os.path.join(DOCS_DIR, name))


def save_pdf(name: str, pages_text, header="Indore Electronics Store — Internal Policy (Confidential)"):
    doc = pymupdf.open()
    for p_no, body in enumerate(pages_text, 1):
        pg = doc.new_page()
        full_text = f"{header}\n\n{body.strip()}\n\nPage {p_no} - Internal Use Only"
        rect = pymupdf.Rect(54, 54, 540, 760)
        pg.insert_textbox(rect, full_text, fontsize=10.5, fontname="helv")
    doc.save(os.path.join(DOCS_DIR, name))
    doc.close()


def generate_all():
    os.makedirs(DOCS_DIR, exist_ok=True)
    # Remove old generated files if re-running
    for fn in os.listdir(DOCS_DIR):
        os.remove(os.path.join(DOCS_DIR, fn))

    # ==================== CUSTOMERS (12 files: incl. v1/v2 conflicts & 1 exact duplicate) ====================
    save_pdf(
        "return_policy_v1.0.pdf",
        [
            "Return Policy — Version 1.0\nEffective Date: 2025-01-15\nDepartment: Customers\n\n"
            "Under the legacy 2025 return policy, customers could return sealed and unsealed electronics within "
            "30 calendar days of delivery for a full refund or store credit. Open-box inspection was optional. "
            "Restocking fee under v1.0 was 0 percent for all categories including laptops and televisions.",
            "Exceptions and Legacy Return Window\n"
            "Accessories such as HDMI cables and phone cases could be exchanged up to 30 days after purchase "
            "at the Rajwada and Vijay Nagar counters. Original invoice was required for refunds exceeding Rs. 5000.",
        ],
    )
    save_pdf(
        "return_policy_v2.0.pdf",
        [
            "Return Policy — Version 2.0\nEffective Date: 2026-06-01\nDepartment: Customers\n\n"
            "This updated return policy supersedes Version 1.0. Customers may return eligible electronics within "
            "7 calendar days of delivery only if unused, in original factory packaging, with all accessories and "
            "warranty seal intact. Large appliances (refrigerators, washing machines, split ACs) are eligible "
            "only for brand-authorized DOA replacement, not discretionary return.",
            "Restocking Fees and Return Inspection\n"
            "Mandatory open-box inspection applies at doorstep or at the Vijay Nagar, Palasia, and Rajwada "
            "service desks. Opened non-defective laptops incur a 10 percent restocking fee under Version 2.0. "
            "Defective items verified within 7 days qualify for zero-fee replacement or full refund.",
        ],
    )
    # Exact duplicate of return_policy_v2.0.pdf (tests SHA-256 duplicate flagging)
    with open(os.path.join(DOCS_DIR, "return_policy_v2.0.pdf"), "rb") as src, open(
        os.path.join(DOCS_DIR, "return_policy_v2.0_copy.pdf"), "wb"
    ) as dst:
        dst.write(src.read())

    save_docx(
        "customer_support_sla_v1.0.docx",
        "Customer Support SLA — Version 1.0 (2025-03-01)",
        [
            "Department: Customers. Effective Date: 2025-03-01. Version: 1.0.",
            "Phone and email queries must receive a first response within 4 business hours.",
            "Escalated billing disputes are resolved within 5 business days.",
        ],
        [["Priority", "First Response", "Resolution Target"], ["High", "4 hours", "2 days"], ["Standard", "12 hours", "5 days"]],
    )
    save_docx(
        "customer_support_sla_v2.0.docx",
        "Customer Support SLA — Version 2.0 (2026-05-10)",
        [
            "Department: Customers. Effective Date: 2026-05-10. Version: 2.0. Supersedes v1.0.",
            "Phone and chat queries must receive a first response within 30 minutes during store hours (10 AM to 9 PM IST).",
            "Email tickets must receive a first response within 2 business hours. Billing disputes are resolved within 48 hours.",
        ],
        [["Priority", "First Response", "Resolution Target"], ["Critical (DOA/Payment)", "15 minutes", "12 hours"], ["High", "30 minutes", "24 hours"], ["Standard", "2 hours", "48 hours"]],
    )
    save_txt(
        "store_hours_and_branches_v1.0.txt",
        "Indore Electronics Store — Store Hours and Branches\nVersion: 1.0 | Effective Date: 2026-01-01 | Department: Customers\n\n"
        "All three Indore branches (Vijay Nagar, Palasia, and Rajwada) operate daily from 10:00 AM to 9:00 PM IST.\n"
        "Service desks close at 8:00 PM IST. Holiday closure applies only on Republic Day (26 Jan), Independence Day (15 Aug), and Gandhi Jayanti (2 Oct).\n"
        "Central helpline number (synthetic): 0731-555-0199. Customer care email: support@indore-electronics.example.",
    )
    save_txt(
        "loyalty_rewards_faq_v1.0.txt",
        "Indore Rewards Loyalty Program FAQ\nVersion: 1.0 | Effective Date: 2026-02-01 | Department: Customers\n\n"
        "Customers earn 2 reward points per Rs. 100 spent on smartphones, laptops, and audio gear. Each reward point equals Rs. 0.50.\n"
        "Points become redeemable 10 days after delivery and expire 12 months from the date of earning.\n"
        "Gold Tier unlocks at Rs. 75,000 annual spend and grants free express delivery within Indore city plus 1 extra point per Rs. 100.",
    )
    save_docx(
        "escalation_matrix_v1.0.docx",
        "Customer Complaint Escalation Matrix",
        [
            "Department: Customers. Version: 1.0. Effective Date: 2026-01-20.",
            "Level 1 handles routine status, invoice copy, and accessory returns. Level 2 handles delayed refunds, courier damage, and warranty disputes.",
            "Level 3 (Store Operations Head) handles legal notices, chargebacks, and refunds above Rs. 50,000.",
        ],
        [["Level", "Owner Role", "Authority Limit", "SLA"], ["L1", "Support Associate", "Up to Rs. 2,000 goodwill", "Same day"], ["L2", "Shift Supervisor", "Up to Rs. 10,000 goodwill", "24 hours"], ["L3", "Operations Head", "Above Rs. 50,000 refund", "48 hours"]],
    )
    save_txt(
        "dpdp_customer_privacy_sop_v1.0.txt",
        "Customer Privacy and DPDP Act 2023 Handling SOP\nVersion: 1.0 | Effective Date: 2026-03-15 | Department: Customers\n\n"
        "Support agents must NEVER ask customers to send full Aadhaar numbers, PAN numbers, full debit/credit card numbers, CVV, or OTPs over chat or email.\n"
        "For identity verification during high-value pickups above Rs. 25,000, inspect masked government ID in person and record only the last 4 digits.\n"
        "Customer data deletion requests under the DPDP Act 2023 must be forwarded to privacy@indore-electronics.example and fulfilled within 30 days.",
    )
    save_txt(
        "exchange_tradein_policy_v1.0.txt",
        "Old Device Exchange and Trade-In Policy\nVersion: 1.0 | Effective Date: 2026-04-01 | Department: Customers\n\n"
        "Customers may trade in working smartphones and laptops up to 5 years old against purchases above Rs. 15,000.\n"
        "Devices must pass a 12-point diagnostic check (screen, battery health >= 70 percent, Wi-Fi, camera, charging port).\n"
        "Data wipe certificate is issued after factory reset before final trade-in credit is deducted from the invoice.",
    )
    save_pdf(
        "gst_invoice_reissue_policy_v1.0.pdf",
        [
            "GST Invoice and B2B Billing Policy\nVersion: 1.0 | Effective Date: 2026-01-12 | Department: Customers\n\n"
            "Business customers requesting GST input tax credit must provide a valid GSTIN at checkout before invoice generation. "
            "Retroactive GSTIN edits are permitted only within the same calendar month and before monthly GSTR-1 filing.",
            "Duplicate invoice PDFs can be reissued within 15 minutes via the L1 support desk using the order ID and registered email. "
            "Invoices are archived securely for 8 financial years per Indian GST compliance rules.",
        ],
    )
    save_txt(
        "price_match_guarantee_v1.0.txt",
        "Indore Price Match Guarantee Policy\nVersion: 1.0 | Effective Date: 2026-03-01 | Department: Customers\n\n"
        "Indore Electronics Store matches authorized Indian retail competitors on identical SKUs with matching manufacturer warranty.\n"
        "Price match requests must be submitted before purchase or within 48 hours of invoicing. Flash sales, refurbished stock, and marketplace coupon stacks are excluded.\n"
        "Maximum price match adjustment per customer per month is Rs. 5,000.",
    )

    # ==================== PRODUCTS (12 files: incl. v1/v2 conflict & 1 exact duplicate) ====================
    save_pdf(
        "extended_warranty_policy_v1.0.pdf",
        [
            "Extended Warranty Protection Plan — Version 1.0\nEffective Date: 2025-02-01 | Department: Products\n\n"
            "Legacy CarePlus Extended Warranty added 1 extra year beyond manufacturer warranty for smartphones and laptops "
            "at 8 percent of invoice value. Accidental liquid damage was excluded under Version 1.0.",
        ],
    )
    save_pdf(
        "extended_warranty_policy_v2.0.pdf",
        [
            "Extended Warranty Protection Plan — Version 2.0\nEffective Date: 2026-07-01 | Department: Products\n\n"
            "CarePlus v2.0 supersedes Version 1.0. Customers can purchase 1-year or 2-year extended warranty within 14 days of device purchase.\n"
            "Laptop CarePlus v2.0 costs 6 percent of invoice value per year and covers functional hardware defects plus one accidental screen replacement with a Rs. 2,500 deductible.",
            "Exclusions\n"
            "Unauthorized third-party repairs, lost/stolen devices, and cosmetic scratches are excluded. Claims are processed through authorized brand service centers with cashless approval inside 3 business days.",
        ],
    )
    save_docx(
        "smartphone_specs_catalog_v1.0.docx",
        "Smartphone Specs & Standard Warranty Matrix",
        [
            "Department: Products. Version: 1.0. Effective Date: 2026-04-15.",
            "All retail smartphones carry 12 months manufacturer warranty on the handset and 6 months warranty on inbox charger/cable.",
        ],
        [
            ["SKU Code", "Model", "RAM/Storage", "MRP (INR)", "Warranty"],
            ["IND-PH-101", "VoltX Pro 5G", "8GB/256GB", "Rs. 29,999", "12 months handset"],
            ["IND-PH-102", "ApexNote 14", "12GB/256GB", "Rs. 44,999", "12 months handset"],
            ["IND-PH-103", "BudgetAir 5G", "6GB/128GB", "Rs. 13,499", "12 months handset"],
        ],
    )
    save_docx(
        "laptop_catalog_specs_v1.0.docx",
        "Laptop Product Specifications & Pricing",
        [
            "Department: Products. Version: 1.0. Effective Date: 2026-05-01.",
            "All laptops include pre-activated Windows 11 Home or Linux as specified. On-site support is included for business-series SKUs.",
        ],
        [
            ["SKU Code", "Model", "CPU/RAM/SSD", "Price (INR)", "On-Site"],
            ["IND-LP-201", "ZenBook Work 14", "Core Ultra 5 / 16GB / 512GB", "Rs. 62,990", "1 year"],
            ["IND-LP-202", "CreatorPro 16", "Core i7 / 32GB / 1TB RTX4060", "Rs. 1,18,500", "2 years"],
            ["IND-LP-203", "EduLite 15", "Ryzen 5 / 8GB / 512GB", "Rs. 38,490", "Carry-in"],
        ],
    )
    save_txt(
        "doa_defect_verification_sop_v1.0.txt",
        "Dead-on-Arrival (DOA) Defect Verification SOP\nVersion: 1.0 | Effective Date: 2026-02-15 | Department: Products\n\n"
        "A product qualifies as DOA if it fails to power on or exhibits a confirmed factory hardware defect within 7 days of delivery.\n"
        "Technicians must capture serial/IMEI photo, unboxing video if available, and run brand diagnostic tool to generate a DOA ticket number.\n"
        "DOA claims for ACs, TVs above 43 inches, and refrigerators require a brand technician home-visit report before replacement dispatch.",
    )
    save_docx(
        "tv_installation_guide_v1.0.docx",
        "Smart TV Wall-Mount Installation Guide & Charges",
        [
            "Department: Products. Version: 1.0. Effective Date: 2026-03-20.",
            "Standard tabletop stand installation is free within Indore municipal limits. Wall-mount installation is booked within 48 hours of TV delivery.",
            "Do not open sealed TV boxes prior to brand technician arrival; premature unboxing voids transit-damage DOA protection.",
        ],
        [["Screen Size", "Standard Wall Mount", "Heavy-Duty Swivel Mount"], ["32 to 43 inch", "Free", "Rs. 1,299"], ["50 to 55 inch", "Rs. 499", "Rs. 1,999"], ["65 inch+", "Rs. 999", "Rs. 2,999"]],
    )
    save_txt(
        "ac_installation_sop_v1.0.txt",
        "Split Air Conditioner Installation SOP\nVersion: 1.0 | Effective Date: 2026-04-10 | Department: Products\n\n"
        "Standard split AC installation covers indoor/outdoor unit mounting and up to 3 meters of copper piping.\n"
        "Extra copper piping is billed at Rs. 850 per meter plus GST. Stabilizer is mandatory for voltage zones outside 180V-260V.\n"
        "Outdoor condenser unit must maintain at least 30 cm rear airflow clearance and weather-shielded bracket mounting.",
    )
    save_txt(
        "audio_accessories_warranty_v1.0.txt",
        "Audio Gear and Accessories Warranty Policy\nVersion: 1.0 | Effective Date: 2026-01-25 | Department: Products\n\n"
        "Wireless earbuds, headphones, and Bluetooth speakers include a 12-month limited brand warranty against manufacturing defects.\n"
        "Ear tips, foam cushions, and braided cables carry a 3-month accessory warranty. Hygiene-sensitive opened earbuds are non-returnable unless defective.",
    )
    save_txt(
        "demo_unit_clearance_rules_v1.0.txt",
        "Showroom Demo Unit & Open-Box Clearance Rules\nVersion: 1.0 | Effective Date: 2026-05-05 | Department: Products\n\n"
        "Clearance/demo units are clearly tagged OPEN-BOX with a 20 to 35 percent discount off MRP.\n"
        "All demo units carry a 6-month Indore Electronics Store functional warranty (excludes minor cosmetic blemishes) and are final sale unless DOA within 48 hours.",
    )
    save_txt(
        "battery_disposal_ewaste_v1.0.txt",
        "Battery Safety and E-Waste Recycling Policy\nVersion: 1.0 | Effective Date: 2026-02-28 | Department: Products\n\n"
        "Swollen or damaged lithium-ion batteries must be isolated in fire-resistant sand buckets and never shipped via standard courier.\n"
        "All three Indore branches host free e-waste drop-off bins compliant with India E-Waste Management Rules 2022. Recycled items are handed to authorized recycler GreenCycle MP.",
    )
    save_txt(
        "product_safety_recall_sop_v1.0.txt",
        "Manufacturer Product Safety Recall SOP\nVersion: 1.0 | Effective Date: 2026-04-22 | Department: Products\n\n"
        "Upon receiving a manufacturer safety recall notice, inventory manager must freeze affected SKU batches within 2 hours across POS and online listings.\n"
        "Support team notifies impacted customers within 24 hours via registered SMS/email with free pickup and full refund or safe replacement options.",
    )
    # Exact duplicate of product_safety_recall_sop_v1.0.txt
    with open(os.path.join(DOCS_DIR, "product_safety_recall_sop_v1.0.txt"), "rb") as src, open(
        os.path.join(DOCS_DIR, "product_safety_recall_sop_v1.0_backup.txt"), "wb"
    ) as dst:
        dst.write(src.read())

    # ==================== ORDERS (12 files: incl. v1/v2 conflict) ====================
    save_docx(
        "shipping_delivery_policy_v1.0.docx",
        "Shipping & Delivery Policy — Version 1.0 (2025-04-01)",
        [
            "Department: Orders. Effective Date: 2025-04-01. Version: 1.0.",
            "Legacy standard delivery within Indore took 4 to 6 business days. Express same-day shipping cost Rs. 299 for all orders.",
        ],
        [["Tier", "Charge", "ETA"], ["Standard", "Rs. 99 (free > Rs. 2,000)", "4-6 business days"], ["Express Same-Day", "Rs. 299", "Same day"]],
    )
    save_docx(
        "shipping_delivery_policy_v2.0.docx",
        "Shipping & Delivery Policy — Version 2.0 (2026-06-15)",
        [
            "Department: Orders. Effective Date: 2026-06-15. Version: 2.0. Supersedes v1.0.",
            "Standard delivery within Indore city is free on orders above Rs. 999 and completes within 2 to 3 business days.",
            "Express same-day delivery costs Rs. 199 (free for Gold Tier members) for orders placed before 2:00 PM IST.",
        ],
        [["Tier", "Charge", "ETA"], ["Standard (Indore)", "Free > Rs. 999 (else Rs. 49)", "2-3 business days"], ["Express Same-Day", "Rs. 199 (Gold: Free)", "Same day if ordered < 2 PM"], ["Outstation MP", "Rs. 149", "4-6 business days"]],
    )
    save_pdf(
        "cod_payment_rules_v1.0.pdf",
        [
            "Cash on Delivery (COD) Rules\nVersion: 1.0 | Effective Date: 2026-01-10 | Department: Orders\n\n"
            "Cash on Delivery is available within Indore city and select Madhya Pradesh PIN codes up to a maximum invoice value of Rs. 25,000.\n"
            "Orders above Rs. 25,000 must be paid via UPI, NetBanking, Debit/Credit Card, or No-Cost EMI.",
            "COD Verification\n"
            "First-time COD orders above Rs. 10,000 require automated OTP confirmation before warehouse dispatch. "
            "Three consecutive failed COD refusals pause COD eligibility for 90 days.",
        ],
    )
    save_txt(
        "refund_processing_sla_v1.0.txt",
        "Refund Processing Timeline and Modes\nVersion: 1.0 | Effective Date: 2026-03-10 | Department: Orders\n\n"
        "Approved refunds are initiated within 24 hours of successful return QC inspection.\n"
        "UPI refunds settle in 1 to 2 business days; Credit/Debit Card refunds settle in 5 to 7 business days; NetBanking takes 3 to 5 business days.\n"
        "COD order refunds are credited via NEFT/UPI only to the verified customer bank account within 3 business days after QC approval.",
    )
    save_txt(
        "order_cancellation_sop_v1.0.txt",
        "Order Cancellation SOP\nVersion: 1.0 | Effective Date: 2026-02-05 | Department: Orders\n\n"
        "Customers can cancel orders free of charge anytime before the order status reaches 'Dispatched'.\n"
        "Once dispatched, cancellation converts to a doorstep refusal or standard return request after delivery.\n"
        "Pre-order flagship smartphones require a Rs. 2,000 booking deposit, fully refundable if cancelled prior to dispatch.",
    )
    save_docx(
        "emi_no_cost_policy_v1.0.docx",
        "No-Cost EMI and Card Financing Policy",
        [
            "Department: Orders. Version: 1.0. Effective Date: 2026-04-05.",
            "No-Cost EMI is offered on eligible orders above Rs. 10,000 across 3, 6, and 9 month tenures with partner banks.",
            "Processing fee of Rs. 199 plus GST may be charged by the issuing bank. Foreclosure or partial cancellation rules follow issuing bank T&C.",
        ],
        [["Tenure", "Min Order Value", "Eligibility"], ["3 Months", "Rs. 10,000", "All electronics"], ["6 Months", "Rs. 18,000", "Smartphones, Laptops, TVs"], ["9 Months", "Rs. 30,000", "Laptops, ACs, 55\"+ TVs"]],
    )
    save_txt(
        "pci_dss_payment_security_v1.0.txt",
        "PCI-DSS Payment Security Basics for Staff\nVersion: 1.0 | Effective Date: 2026-03-25 | Department: Orders\n\n"
        "Staff must NEVER record, type, screenshot, or store customer 16-digit card numbers, expiry dates, CVV, or PINs in tickets, spreadsheets, or chat tools.\n"
        "All online card payments flow strictly through the tokenized PCI-DSS Level 1 payment gateway. Phone-based payment requests must send a secure payment link only.",
    )
    save_txt(
        "open_box_delivery_checklist_v1.0.txt",
        "Open-Box Delivery Verification Checklist\nVersion: 1.0 | Effective Date: 2026-05-12 | Department: Orders\n\n"
        "Courier partners must cut the outer tamper-evident seal in the customer's presence and confirm model, serial/IMEI, physical screen integrity, and inbox accessories.\n"
        "Customers share the delivery OTP only AFTER completing physical inspection. Transit damage reported after OTP sign-off without unboxing proof escalates to L2 review.",
    )
    save_txt(
        "dispatch_packaging_sop_v1.0.txt",
        "Warehouse Dispatch & Protective Packaging SOP\nVersion: 1.0 | Effective Date: 2026-02-18 | Department: Orders\n\n"
        "Fragile electronics (monitors, TVs, laptops) require double-wall corrugated cartons, 2-layer bubble wrap, and 'FRAGILE — THIS SIDE UP' labels.\n"
        "Tamper-evident barcode tape must cover all seams; dispatch video recording captures packing of orders valued above Rs. 15,000.",
    )
    save_txt(
        "order_hold_fraud_checks_v1.0.txt",
        "Order Hold and Fraud Screening Policy\nVersion: 1.0 | Effective Date: 2026-03-18 | Department: Orders\n\n"
        "Orders exceeding Rs. 60,000 with mismatched billing and shipping addresses enter a temporary 6-hour fraud verification hold.\n"
        "Risk team confirms order intent via registered phone call; unverified orders are auto-cancelled and refunded within 48 hours.",
    )
    save_txt(
        "bulk_corporate_orders_v1.0.txt",
        "Bulk and Corporate Procurement Orders Policy\nVersion: 1.0 | Effective Date: 2026-04-08 | Department: Orders\n\n"
        "Orders of 10 or more identical units qualify for corporate tier discounts (4 to 9 percent depending on category) and a dedicated account manager.\n"
        "Payment terms for approved Indore corporate partners are 50 percent advance and 50 percent within 15 days of delivery.",
    )
    save_txt(
        "damaged_in_transit_claim_sop_v1.0.txt",
        "Damaged-in-Transit Courier Claim SOP\nVersion: 1.0 | Effective Date: 2026-05-01 | Department: Orders\n\n"
        "Customers must report visible shipping damage within 48 hours of delivery with 4 clear photos (outer box, shipping label, inner cushioning, damaged product).\n"
        "Verified claims receive replacement dispatch within 2 business days while the operations team files a parallel insurer claim with the courier partner.",
    )

    files = sorted(os.listdir(DOCS_DIR))
    print(f"Generated {len(files)} synthetic Indore Electronics Store documents in {DOCS_DIR}")
    return files


if __name__ == "__main__":
    generate_all()
