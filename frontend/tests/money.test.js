import { expect, it } from 'vitest';
import { formatMoney } from '../src/lib';

it.each([
  [0, '₹0'],
  [29, '₹0.29'],
  [100, '₹1'],
  [10010, '₹100.10'],
  [9999929, '₹99,999.29'],
  [-29, '-₹0.29'],
  [8999999999999999, '₹8,99,99,99,99,99,999.99'],
])('preserves integer paise %s in compact currency display', (paise, expected) => {
  expect(formatMoney(paise)).toBe(expected);
});
