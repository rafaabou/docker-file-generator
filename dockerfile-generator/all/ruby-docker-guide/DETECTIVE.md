# RUBY DOCKER DETECTIVE — 10 Steps for ANY Ruby Application

## Step 1 — Framework (Rails or Sinatra?)

```bash
grep -E '"(rails|sinatra|puma|sidekiq)"' Gemfile | head -5
```

- `rails` → RAILS template (puma + precompile + master key).
- `sinatra` → SINATRA template (rackup, tiny).
- `puma` without rails → plain Rack app.

---

## Step 2 — Ruby Version

```bash
grep -E "^ruby |ruby \"" Gemfile .ruby-version .tool-versions 2>/dev/null | head -3
```

- What you see: `ruby "3.3.0"` or `.ruby-version` = `3.3.8`
- What you use: `FROM ruby:3.2-alpine` (match minor).

---

## Step 3 — Lockfile (receipt)

```bash
ls Gemfile.lock
```

- Present → `COPY Gemfile Gemfile.lock ./` + `bundle install`.
- Groups matter (Step 4): production skips dev/test.

---

## Step 4 — Bundle Groups (toolbox stays home)

```bash
grep -A 10 "group :development" Gemfile | head -12
```

- What you use: `RUN bundle config set --local without 'test development' && bundle install`
  (rspec/rubocop never ship).

---

## Step 5 — Port

```bash
grep -rn "port\|PORT\|bind" config/puma.rb config.ru app.rb 2>/dev/null | head -5
```

- Puma default: **3000**. `bind 'tcp://0.0.0.0:3000'` = Docker-ready.
- What you use: `EXPOSE 3000` (PENCIL until `Listening on` log).

---

## Step 6 — Health

```bash
grep -rn "health\|/ping\|/up" config/routes.rb app.rb 2>/dev/null | head -5
```

- Rails 7.1+: built-in `/up` (no code needed — verify it exists!).
- Older/sinatra: hand-mapped or skip.

---

## Step 7 — Secrets (THE Ruby trap)

```bash
grep -rn "SECRET_KEY_BASE\|RAILS_MASTER_KEY\|ENV\[" config/ app.rb 2>/dev/null | head -8; ls config/master.key config/credentials.yml.enc 2>/dev/null
```

- Rails needs EITHER `config/master.key` (NEVER in image!) OR
  `RAILS_MASTER_KEY` env at runtime.
- What you use: `-e RAILS_MASTER_KEY=...` (+ never COPY master.key).

---

## Step 8 — Native Gems (build tools?)

```bash
grep -E "(nokogiri|pg|mysql2|sqlite3|puma|bcrypt|rugged)" Gemfile
```

- Match → builder needs `build-base` (+ `postgresql-dev`/`mysql-dev`
  for pg/mysql2, `sqlite-dev` for sqlite3).
- No match → plain bundle install.

---

## Step 9 — Assets (Rails only)

```bash
grep -rn "precompile\|assets" Rakefile config/ 2>/dev/null | head -3; ls app/assets 2>/dev/null
```

- Has assets → `RUN bundle exec rails assets:precompile` at BUILD
  (needs SECRET_KEY_BASE_DUMMY=1 for the compile step!).

---

## Step 10 — Tests

```bash
bundle exec rspec 2>&1 | tail -3 || bundle exec rake test 2>&1 | tail -3
```

- Green outside = version proven. Never ships (Step 4 groups).
