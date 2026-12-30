import assert from 'node:assert/strict'
import { practiceForDate } from '../dbt-skills-tracker/src/lib/dailyPractice.js'
assert.equal(practiceForDate('2026-12-31').id, 1)
assert.equal(practiceForDate('2026-12-30').id, 26)
assert.equal(practiceForDate('2027-01-26').id, 1)
assert.equal(practiceForDate('2027-02-30'), null)
assert.equal(practiceForDate('invalid'), null)
console.log('Daily practice date selection passed')
