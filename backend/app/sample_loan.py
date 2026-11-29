"""Built-in sample agreements. They always work: no OCR, no network, no key."""

MICROFINANCE_TEXT = """SAMPLE MICROFINANCE PVT LTD
LOAN AGREEMENT (JOINT LIABILITY GROUP)

Borrower name: ______________________   Group: ______________________

1. Loan Amount: The Lender agrees to lend the Borrower a sum of Rs. 50,000 (Rupees Fifty Thousand only).
2. Repayment: The loan shall be repaid in 12 (twelve) equal monthly instalments (EMI) of Rs. 4,950 each, starting one month after disbursement.
3. Processing Fee: A non-refundable processing fee of Rs. 1,500 will be deducted from the loan amount at disbursement.
4. Late Payment: A late payment penalty of Rs. 500 will be charged for each missed or delayed instalment. In addition, overdue amounts will attract interest at 2% per month.
5. Security: This is an unsecured loan. No collateral or gold is required.
6. Default: If the Borrower fails to pay 3 consecutive instalments, the entire outstanding amount becomes immediately payable, the account may be reported to credit bureaus, and the Lender may take legal recovery action.
7. The Borrower confirms that the terms of this agreement have been explained in a language understood by the Borrower.

Signature / Thumb impression of Borrower: ______________
"""

GOLD_TEXT = """SAMPLE GOLD FINANCE LTD
GOLD LOAN AGREEMENT

1. Loan Amount: Rs. 40,000/- (Rupees Forty Thousand only).
2. Security: Gold ornaments weighing 20 grams (22 carat) are pledged with the Lender.
3. Tenure: 6 months. Monthly instalment (EMI): Rs. 7,200.
4. Interest: 1.5% per month.
5. Processing fee: Rs. 400.
6. Late fee: Rs. 300 per delayed instalment.
7. Default and Auction: If the Borrower misses 2 instalments, the Lender may auction the pledged gold after 15 days notice to recover the dues.
8. Prepayment: The loan may be closed early without any charge.

Signature / Thumb impression of Borrower: ______________
"""

SAMPLES = {
    "microfinance": MICROFINANCE_TEXT,
    "gold": GOLD_TEXT,
}

# Safety net: if the rule-based extractor ever misses a field on the built-in
# text, these values are used so the demo never breaks. Tests assert the
# extractor finds all of them by itself.
SAMPLE_FALLBACK_VALUES = {
    "microfinance": {
        "lender": "Sample Microfinance Pvt Ltd",
        "principal": 50000, "emi": 4950, "tenure_months": 12, "processing_fee": 1500,
        "late_penalty": 500, "overdue_interest_pct_month": 2.0,
        "collateral": {"type": "none", "gold_grams": None},
    },
    "gold": {
        "lender": "Sample Gold Finance Ltd",
        "principal": 40000, "emi": 7200, "tenure_months": 6, "processing_fee": 400,
        "late_penalty": 300,
        "collateral": {"type": "gold", "gold_grams": 20.0},
    },
}
