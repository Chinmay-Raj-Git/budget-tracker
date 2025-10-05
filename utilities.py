import re

def parse_receipt_text(text):
    # --- Extract merchant/source name (combine first 2 valid lines) ---
    lines = text.split('\n')
    merchant_lines = []
    for line in lines:
        if line.strip() and any(c.isalpha() for c in line):
            merchant_lines.append(line.strip())
        if len(merchant_lines) == 2:
            break
    source = ' '.join(merchant_lines) if merchant_lines else None

    # --- Extract amounts (decimal preferred) ---
    decimal_matches = re.findall(r'(?:₹|\$)?\s?\d+\.\d{2}', text)
    if decimal_matches:
        amount_raw = decimal_matches[-1]  # last one usually the total
    else:
        # fallback to whole numbers if decimals not found
        int_matches = re.findall(r'(?:₹|\$)?\s?\d+', text)
        amount_raw = int_matches[-1] if int_matches else None

    # Clean the amount string (remove currency and spaces)
    if amount_raw:
        amount = re.sub(r'[^\d\.]', '', amount_raw)
    else:
        amount = None

    # Optional: sanity check (e.g., reject large unrealistic totals)
    if amount and float(amount) > 100000:
        amount = None

    return source, amount
