import { formatCnpj, formatDate, formatDateTime, formatMoney } from "./format";

test("dinheiro no formato brasileiro", () => {
  expect(formatMoney("38920.50")).toBe("38.920,50");
  expect(formatMoney("0.3")).toBe("0,30");
  expect(formatMoney("1234567.891")).toBe("1.234.567,89");
  expect(formatMoney(null)).toBe("—");
});

test("datas", () => {
  expect(formatDate("2027-01-14")).toBe("14/01/2027");
  expect(formatDate(null)).toBe("—");
  expect(formatDateTime("2026-12-15T12:42:00+00:00", "America/Sao_Paulo")).toBe("15/12 09:42");
});

test("cnpj", () => {
  expect(formatCnpj("09182736000100")).toBe("09.182.736/0001-00");
  expect(formatCnpj("123")).toBe("123");
});
