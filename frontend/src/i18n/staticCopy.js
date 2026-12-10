/**
 * @fileoverview Texts that the chat page shows before or without a backend
 * reply: the welcome message, error messages and suggested prompts.
 *
 * The long page texts (home page, labels) are in translations.js.
 */

/** @const {!Object} */
export const STATIC_COPY = {
  en: {
    welcome:
      'Welcome to Veygo. Tell me what you need in a car, and I’ll help you ' +
      'find the right match in Egypt.',
    networkError:
      'I couldn’t reach the chat service. Please check that the backend is ' +
      'running, then try again.',
    sendError: 'Connection error',
    prompts: {
      start: [
        'I need a family car under 1.5 million with 5 seats',
        'SUV under 1.8M EGP',
        'Best fuel economy for Cairo commute',
      ],
      refine: [
        'Make it cheaper',
        'I want it more spacious',
        'Compare the first two',
      ],
    },
    requirements: {},
  },
  ar: {
    welcome:
      'مرحباً بك في Veygo. أخبرني عن السيارة التي تبحث عنها، وسأساعدك في ' +
      'العثور على الأنسب في مصر.',
    networkError:
      'تعذر الاتصال بخدمة المحادثة. تأكد من تشغيل الخادم ثم حاول مرة أخرى.',
    sendError: 'تعذر الاتصال',
    prompts: {
      start: [
        'عايز عربية عائلية تحت مليون ونص',
        'سيارة SUV تحت ١٫٨ مليون',
        'أقل استهلاكاً للوقود في مشاوير القاهرة',
      ],
      refine: ['خليها أرخص', 'عايزها أوسع', 'قارن أول عربيتين'],
    },
    requirements: {
      max_price: 'الحد الأقصى للسعر',
      min_price: 'الحد الأدنى للسعر',
      min_seats: 'عدد المقاعد',
      brand: 'الماركة',
      body_type: 'نوع الهيكل',
      transmission: 'ناقل الحركة',
      condition: 'الحالة',
      fuel_type: 'نوع الوقود',
      usage: 'الاستخدام',
    },
    send: 'إرسال',
    egypt: 'مصر',
    footer: 'اختيار واثق يبدأ بمعلومة واضحة.',
  },
};
