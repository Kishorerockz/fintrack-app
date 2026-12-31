/** Font Awesome icon for a category, matched on a word in its name so custom ones get one too */
const ICONS = [
  [/grocer|supermarket/, 'fa-basket-shopping'],
  [/food|dining|restaurant|lunch|dinner/, 'fa-utensils'],
  [/coffee|cafe/, 'fa-mug-hot'],
  [/fuel|petrol|gas station/, 'fa-gas-pump'],
  [/transport|taxi|\bcab\b|\bbus\b|metro|commut/, 'fa-bus'],
  [/travel|vacation|trip|flight/, 'fa-plane'],
  [/\bcar\b|vehicle/, 'fa-car'],
  [/shop|cloth/, 'fa-bag-shopping'],
  [/entertain|movie|\bfun\b|game/, 'fa-film'],
  [/health|medic|doctor|pharma/, 'fa-heart-pulse'],
  [/fitness|gym|sport/, 'fa-dumbbell'],
  [/educat|school|book|course/, 'fa-graduation-cap'],
  [/\brent|home|hous/, 'fa-house'],
  [/subscri|stream/, 'fa-rotate'],
  [/bill|utilit|electric|water|phone|internet/, 'fa-file-invoice'],
  [/insur|emergency/, 'fa-umbrella'],
  [/gift|donat|charity|wedding/, 'fa-gift'],
  [/emi|loan|debt/, 'fa-calendar-check'],
  [/saving|invest|retire/, 'fa-piggy-bank'],
  [/gadget|tech|electronic/, 'fa-laptop'],
  [/\bpets?\b/, 'fa-paw'],
  [/personal|beauty|care/, 'fa-user']
]

export const categoryIcon = (name) => {
  const text = String(name || '').toLowerCase()
  return ICONS.find(([words]) => words.test(text))?.[1] || 'fa-tag'
}
