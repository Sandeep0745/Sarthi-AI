export const FIELD_LABELS: Record<string, [string, string]> = {
  citizen_name: ["आपका नाम", "Your name"], phone_last4: ["फ़ोन के आखिरी 4 अंक", "Phone last 4 digits"],
  amount_inr: ["रकम", "Amount"], txn_date: ["तारीख़", "Date"], upi_ref: ["UPI संदर्भ संख्या", "UPI reference"],
  merchant_name: ["दुकानदार", "Merchant"], bank: ["आपका बैंक", "Your bank"], upi_app: ["UPI ऐप", "UPI app"], consumer_number: ["उपभोक्ता नंबर", "Consumer number"],
  bill_month: ["बिल का महीना", "Bill month"], billed_amount_inr: ["बिल की रकम", "Billed amount"],
  usual_amount_inr: ["आम तौर पर बिल", "Usual bill"], meter_reading: ["मीटर रीडिंग", "Meter reading"], description: ["विवरण", "Description"],
};
export const ACTION_LABELS: Record<string, [string, string]> = {
  navigate_helpline_menu: ["हेल्पलाइन का मेन्यू चलाना", "Navigate the helpline menu"],
  share_approved_fields: ["ऊपर लिखी जानकारी बताना", "Share only the details listed above"],
  register_complaint: ["शिकायत दर्ज करवाना", "Register the complaint"],
  record_reference_id: ["शिकायत संख्या लिख लेना", "Note the complaint reference number"],
};
export function fieldLabel(k: string, hi: boolean) { const l = FIELD_LABELS[k]; return l ? (hi ? l[0] : l[1]) : k; }
export function fieldValue(k: string, v: unknown, hi = false): string {
  if (typeof v === "number" && /amount/.test(k)) return `₹${v.toLocaleString("en-IN")}`;
  if (typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v)) {
    const d = new Date(`${v}T00:00:00`);
    if (!isNaN(d.getTime())) return d.toLocaleDateString(hi ? "hi-IN" : "en-IN", { day: "numeric", month: "long", year: "numeric" });
  }
  return String(v);
}
export function fmtDate(iso: string, hi: boolean) {
  try { return new Date(iso).toLocaleString(hi ? "hi-IN" : "en-IN", { dateStyle: "medium", timeStyle: "short" }); } catch { return iso; }
}
export const CATEGORY_LABEL: Record<string, [string, string]> = {
  upi_failed_merchant: ["UPI भुगतान विफल (दुकानदार)", "Failed UPI payment (merchant)"],
  upi_failed_p2p: ["UPI भुगतान विफल (व्यक्ति)", "Failed UPI payment (person)"],
  electricity_bill_high: ["बिजली बिल गड़बड़", "Wrong electricity bill"],
  unknown: ["शिकायत", "Complaint"],
};
