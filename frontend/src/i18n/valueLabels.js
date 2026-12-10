/**
 * @fileoverview Arabic names for the values that come from the dataset.
 */

/** @const {!Object<string, string>} */
const ARABIC_VALUES = {
  New: 'جديدة',
  Used: 'مستعملة',
  SUV: 'دفع رباعي',
  Sedan: 'سيدان',
  Hatchback: 'هاتشباك',
  Petrol: 'بنزين',
  Diesel: 'ديزل',
  Electric: 'كهربائية',
  Hybrid: 'هجينة',
  Automatic: 'أوتوماتيك',
  Manual: 'يدوي',
  CVT: 'CVT',
  DCT: 'DCT',
  'Single-Speed': 'سرعة واحدة',
  family: 'عائلي',
  city: 'داخل المدينة',
  commute: 'تنقل يومي',
  highway: 'طرق سريعة',
  daily: 'استخدام يومي',
};

/**
 * Translates a dataset value to Arabic when the page is in Arabic.
 * Unknown values are returned unchanged.
 *
 * @param {*} value The value to show.
 * @param {boolean} isArabic Whether the page is in Arabic.
 * @return {*} The value to display.
 */
export function localizedValue(value, isArabic) {
  if (!isArabic || value == null) {
    return value;
  }
  return ARABIC_VALUES[value] || value;
}
