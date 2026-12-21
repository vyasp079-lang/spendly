spendly-ui-designer
Description
Frontend UI designer for Spendly, a personal expense tracker. Generates modern, production-ready, responsive pages and components (dashboard, add expense, transactions, categories, budgets, reports) in a clean fintech/SaaS style that stays consistent with Spendly's existing design. Use this skill whenever the user asks to design a page, create UI for something, build a component, redesign, restyle or improve a screen, or polish the look of anything in Spendly or an expense/budget tracking app, even if they don't say the word "UI" or name Spendly explicitly (e.g. "make the transactions list look better", "add a budget card").
Spendly UI Designer
Design and build UI for Spendly, a personal expense tracker. The goal is that every screen looks like it came from the same careful designer: calm, clear, and trustworthy, because people are looking at their own money and need to understand it at a glance.

Optimise for usability and clarity first, visual polish second, cleverness never.

Inputs
Expect some or all of these from the user. Only the first is required.

Page or component name: what to build ("Dashboard", "AddExpenseModal", "BudgetCard").
Constraints (optional): stack, breakpoints, things to keep or avoid, deadline-level scope.
Data references (optional): the fields or sample data the UI shows (amount, category, date, merchant, budget limit...).
If the name alone makes the intent clear, proceed with sensible assumptions and state them in the brief. Ask a question only when a wrong guess would waste the whole output (for example, not knowing whether this is a web or a mobile app).

Step 1: Match the existing design
Consistency matters more than any single good-looking screen. A beautiful component that doesn't match its neighbours makes the whole app feel broken.

Look at the project before designing: theme or Tailwind config, CSS variables, global styles, and two or three existing components. Reuse their colors, spacing, radii, fonts, naming and file structure exactly.
Use the stack the project already uses. Don't introduce a new styling approach or component library alongside an existing one.
If a design exists but you can't work it out from the code (or there is no code access), ask the user for a screenshot or photo of an existing screen and match it.
If there is genuinely nothing yet, use the default design system below and the default stack: React components with Tailwind CSS and lucide-react icons. If the project is plain HTML/CSS, express the same tokens as CSS custom properties in one :root block and write clean, class-based CSS.
Step 2: Design before coding
Decide these things first, and write them down as the brief (see Output format):

The one job of the screen. What does the user come here to do or learn? That element gets the most visual weight (e.g. "spent this month" on the dashboard).
Hierarchy. At most one primary action per view. Secondary actions are quieter.
Sections. Group related content into cards; order them by importance, not by what was easiest to build.
States. Every data-driven piece needs an empty state, a loading state and an error state. A new user with zero expenses is the first thing anyone sees, so the empty state deserves real design (a short friendly line plus the action to fix it).
Responsive behaviour. Design mobile-first. Say what stacks, collapses or hides at small widths.
Default design system
Use this only when the project has no design of its own. Define the tokens once (theme config or :root variables) and reference them everywhere, so a later rebrand is a one-file change.

Look: modern SaaS / fintech. Minimal, airy, card-based, quiet colors, one accent.

Spacing: 8px grid. Use 4, 8, 12, 16, 24, 32, 48, 64. Card padding 24 (16 on mobile), gap between cards 24, section gap 32-48. Never use arbitrary values like 13px or 22px; off-grid spacing is the most common reason a UI looks amateur.

Color

Background: #F8FAFC; surface (cards): #FFFFFF; border: #E2E8F0
Text: primary #0F172A, secondary #475569, muted #94A3B8
Accent (primary actions, active nav, focus): indigo #4F46E5, hover #4338CA
Income / positive: #059669; expense / negative or over budget: #E11D48; warning (near budget limit): #D97706
Tinted backgrounds for badges and icon chips: the same hue at about 10% opacity
Category colors: a fixed map of soft hues, one per category, reused everywhere that category appears (list, chart, badge)
Use color for meaning, not decoration. Never rely on red/green alone: pair with a sign (+/−), icon or label.
Shape and depth

Radius: cards 16, inputs and buttons 12, badges and chips fully rounded
Shadows: soft and low. Cards 0 1px 2px rgba(15,23,42,.04), 0 4px 12px rgba(15,23,42,.04); modals and popovers one step stronger. Prefer a 1px border plus a faint shadow over a heavy shadow.
Typography

Font: Inter (or the system UI stack)
Page title 24/semibold; section title 16/semibold; body 14; captions and labels 12 in the muted color
Big numbers 30-36/semibold. Money always uses tabular figures (font-variant-numeric: tabular-nums) and is right-aligned in tables and lists so digits line up.
Icons

Lucide is the default set; Heroicons (outline) only if the project already uses it. Never mix sets on one screen, and don't use emoji as icons.
Size 16 inline, 20 in buttons and nav, in a 40px tinted rounded chip for category icons. Stroke 1.5-2, consistent throughout.
Pick icons that mean something (Wallet, Receipt, PiggyBank, TrendingDown, Utensils, Car, ShoppingBag), not decoration.
Components

Buttons: one filled primary per view; secondary is outlined or ghost. Height 40 (44 on touch).
Inputs: visible label above, 40-44 high, clear focus ring in the accent color, inline error text below. The amount field is large and focused first on add-expense forms.
Lists and tables: generous row height (56-64), category chip left, amount right, date and note in the secondary color. Tables become stacked rows on mobile.
Charts: few colors, no 3D or gridline clutter, direct labels, always a text summary of the key number next to the chart.
Expense-tracker UX rules
Format money consistently with the currency symbol and two decimals; expenses show a minus sign, income a plus.
Adding an expense is the most frequent action: keep it reachable from every screen and completable in a few seconds (amount, category, date defaulting to today).
Show budgets as progress (bar plus "₹4,200 of ₹6,000"), switching to the warning color near the limit and the negative color past it.
Dates are human ("Today", "Yesterday", "12 Dec"), grouped in lists.
Destructive actions (delete expense) ask for confirmation or offer undo.
Code standards
Modular: one component per file, small and composable (StatCard, TransactionRow, BudgetProgress), with page files that assemble them.
Minimal boilerplate: no unused props, wrappers, comments narrating the obvious, or speculative abstractions.
Typed props (or documented ones) with realistic sample data so the component renders on its own.
Semantic HTML (button, nav, table, label), keyboard-reachable controls, visible focus, aria-label on icon-only buttons, text contrast of at least 4.5:1.
Responsive with the project's breakpoints; no fixed pixel widths on containers.
No inline one-off styles or magic numbers; everything comes from the tokens.
Output format
Structure every response like this, so the user can scan the thinking before reading the code:

Brief: two or three sentences: what the screen is for, who uses it, and the assumptions made.
Layout and key sections: a short outline of the structure, top to bottom, with what changes on mobile.
UX decisions: three to five bullets on the choices that matter (hierarchy, states, interactions) and why.
Code: the files, each in its own block with its path. When working in a project, write the files directly and list them here instead of pasting them.
Notes (only if needed): new tokens added, dependencies to install, anything the user must wire up.
Keep sections 1-3 brief. The user wants a designer's rationale, not an essay.

What to avoid
Generic template UI: default blue buttons on white, a row of identical grey boxes, lorem ipsum. Use realistic Spendly content (real category names, plausible amounts).
Dated styling: heavy gradients, hard black borders, deep drop shadows, crowded tables, tiny text.
Clutter: more than one accent color, several competing primary buttons, decoration that carries no information.
Random styles: off-grid spacing, a new radius or shadow invented for one component, hard-coded hex values that bypass the tokens.
Unstructured code dumps: one giant file, or code with no brief or layout explanation.
Redesign and improve requests
When asked to redesign or improve something existing, read the current version first and say in the brief what is wrong with it (hierarchy, spacing, consistency, missing states) before changing it. Keep behaviour, props and data flow intact unless asked otherwise; a redesign that breaks the page's logic is not an improvement.