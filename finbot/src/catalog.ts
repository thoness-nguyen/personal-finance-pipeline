// Categories mirror the sheet's MASTERLIST; aliases map what you type to a category.
// The bot refreshes CATEGORIES from MASTERLIST at startup (sheet.ts), these are the defaults.

export const ACC_SAVINGS = "savings (SC Bank)";
export const ACC_EXPENSE = "expense (ACB)";
export const ACC_CREDIT = "credit (SC Credit)";

export type Category = Record<string, string[]>;

export const CATEGORIES: Category = {
  "Food & Drinks": ["Daily meals", "Coffee/Drinks", "Snacks", "Eating out"],
  Transportation: ["Fuel", "Grab/Taxi", "Parking", "Others"],
  "Housing & Bills": ["Rent", "Electricity", "Water", "Internet/Phone", "Others"],
  "Personal Care": ["Gym", "Haircut", "Medicine", "Others"],
  Entertainment: ["Movies", "Badminton", "Hobbies", "Games", "Others"],
  Education: ["Degree", "Tuition", "Courses", "Books"],
  Dating: ["Dinner", "Gifts", "Activities", "Others"],
  Family: ["Mom allowance", "Family extra", "Others"],
  Shopping: ["Clothes", "Electronics", "Others"],
  Miscellaneous: ["Others"],
};

export interface AliasTarget {
  category: string;
  sub: string;
  type?: "expense" | "income";
}

const A = (category: string, sub: string, type?: "income"): AliasTarget => ({ category, sub, type });

// Keys are normalised (lower case, no Vietnamese accents). Multi-word keys are allowed.
export const ALIASES: Record<string, AliasTarget> = {
  cf: A("Food & Drinks", "Coffee/Drinks"), cafe: A("Food & Drinks", "Coffee/Drinks"),
  coffee: A("Food & Drinks", "Coffee/Drinks"), "ca phe": A("Food & Drinks", "Coffee/Drinks"),
  "tra sua": A("Food & Drinks", "Coffee/Drinks"), nuoc: A("Food & Drinks", "Coffee/Drinks"),
  an: A("Food & Drinks", "Daily meals"), com: A("Food & Drinks", "Daily meals"),
  "an sang": A("Food & Drinks", "Daily meals"), "an trua": A("Food & Drinks", "Daily meals"),
  "an toi": A("Food & Drinks", "Daily meals"), pho: A("Food & Drinks", "Daily meals"),
  "an ngoai": A("Food & Drinks", "Eating out"), "nha hang": A("Food & Drinks", "Eating out"),
  snack: A("Food & Drinks", "Snacks"), "an vat": A("Food & Drinks", "Snacks"),
  xang: A("Transportation", "Fuel"), fuel: A("Transportation", "Fuel"),
  grab: A("Transportation", "Grab/Taxi"), taxi: A("Transportation", "Grab/Taxi"), be: A("Transportation", "Grab/Taxi"),
  "gui xe": A("Transportation", "Parking"), parking: A("Transportation", "Parking"),
  "tien nha": A("Housing & Bills", "Rent"), rent: A("Housing & Bills", "Rent"),
  dien: A("Housing & Bills", "Electricity"), "tien nuoc": A("Housing & Bills", "Water"),
  wifi: A("Housing & Bills", "Internet/Phone"), internet: A("Housing & Bills", "Internet/Phone"),
  "4g": A("Housing & Bills", "Internet/Phone"),
  gym: A("Personal Care", "Gym"), "cat toc": A("Personal Care", "Haircut"),
  thuoc: A("Personal Care", "Medicine"),
  phim: A("Entertainment", "Movies"), movie: A("Entertainment", "Movies"),
  "cau long": A("Entertainment", "Badminton"), badminton: A("Entertainment", "Badminton"),
  game: A("Entertainment", "Games"),
  "hoc phi": A("Education", "Degree"), degree: A("Education", "Degree"),
  course: A("Education", "Courses"), sach: A("Education", "Books"), book: A("Education", "Books"),
  "quan ao": A("Shopping", "Clothes"), clothes: A("Shopping", "Clothes"),
  shopee: A("Shopping", "Others"), "dien tu": A("Shopping", "Electronics"),
  me: A("Family", "Mom allowance"), mom: A("Family", "Mom allowance"),
  date: A("Dating", "Activities"), "hen ho": A("Dating", "Activities"), qua: A("Dating", "Gifts"),
  luong: A("Income", "Salary", "income"), salary: A("Income", "Salary", "income"),
};
