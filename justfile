default:
    @just --list

# run the test suite
test *args:
    uv run pytest {{args}}

# lint and check formatting
lint:
    uv run ruff check
    uv run ruff format --check

# format code and apply safe lint fixes
fmt:
    uv run ruff format
    uv run ruff check --fix

# type check
typecheck:
    uv run ty check

# build the examples (but house.mtp, which is not a figure), the demo, the shared cases and the web runtime's fixtures to .mtpc, for the dev page and the tests
web-examples:
    mkdir -p web/test/data/shared web/test/data/runtime web/test/data/demo web/test/data/examples
    find web/test/data/shared web/test/data/runtime web/test/data/demo web/test/data/examples -type f \( -name '*.mtp' -o -name '*.mtpc' \) -delete
    for f in tests/shared/*.mtp; do uv run mtp compile "$f" -o "web/test/data/shared/$(basename "$f" .mtp).mtpc"; cp "$f" web/test/data/shared/; done
    for f in examples/*.mtp; do [ "$f" = examples/house.mtp ] && continue; uv run mtp compile "$f" -o "web/test/data/examples/$(basename "$f" .mtp).mtpc"; cp "$f" web/test/data/examples/; done
    for f in web/test/fixtures/runtime/*.mtp; do uv run mtp compile "$f" -o "web/test/data/runtime/$(basename "$f" .mtp).mtpc"; cp "$f" web/test/data/runtime/; done
    for f in web/demo/*.mtp; do uv run mtp compile "$f" -o "web/test/data/demo/$(basename "$f" .mtp).mtpc"; cp "$f" web/test/data/demo/; done

# run the web runtime's tests
web-test *args: web-examples
    cd web && pnpm test {{args}}

# serve a page that draws any example with the web runtime
web-dev: web-examples
    cd web && pnpm exec vite

# type check the web runtime
web-typecheck:
    cd web && pnpm typecheck

# build the web runtime bundle (web/dist/mathterpiece.js)
build-web:
    cd web && pnpm build

# run the Emacs mode's tests
emacs-test:
    emacs --batch -L editors -l editors/mtp-mode.el -l editors/mtp-mode-test.el -f ert-run-tests-batch-and-exit

# run lint, type check, and tests, for Python and the web runtime
check: lint typecheck test web-typecheck web-test

# time compiling each example against scripts/perf/compile-times.json and fail at over 30% and 20 ms slower; the baseline is this machine's times, so on another machine record its own first with --update
compile-times *args:
    uv run python scripts/perf/compile_times.py {{args}}

# open each example's built page in Chromium as a phone (390x844, touch, CPU 4 times slower) and fail when it draws in over 2 s or an update does over 16 ms of work (handlers, style and layout, and the next frame's callbacks; waiting for the screen is left out)
phone-speed *examples: _web-ready
    cd web && node perf/phone.mjs {{examples}}

# install the web runtime's packages and Chromium, and build the runtime bundle mtp build puts in a page
_web-ready:
    cd web && pnpm install --frozen-lockfile && pnpm build && pnpm exec playwright install chromium

# serve the spec site at http://127.0.0.1:8820, building it again and reloading the page on each save
spec:
    uv run --group docs sphinx-autobuild -E -W --keep-going docs docs/_build/html --host 127.0.0.1 --port 8820 --watch mathterpiece --watch docs/_ext

# build the spec site once into docs/_build/html
spec-build:
    uv run --group docs sphinx-build -E -W --keep-going -b html -d docs/_build/doctrees docs docs/_build/html

# check every link of the spec site, internal and external, and fail on a broken one
spec-linkcheck:
    uv run --group docs sphinx-build -E -W --keep-going -b linkcheck -d docs/_build/doctrees docs docs/_build/linkcheck
    uv run --group docs sphinx-build -E -W --keep-going -b html -d docs/_build/doctrees docs docs/_build/html
    uv run --no-project python docs/_ext/check_local_links.py docs/_build/html

# build the spec site and publish it to its fixed draft address on Netlify, https://draft--mtp-spec.netlify.app, to read on a phone
spec-preview: spec-build
    npx -y --loglevel=silent netlify-cli@27.16.2 deploy --dir docs/_build/html --site d1eaf3d8-0626-4e13-a3a1-c9ed535b30da --alias draft --json | uv run --no-project python -c "import json, sys; print(json.load(sys.stdin)['deploy_url'])"

# build the spec with only the approved pages in full (spec_approved in docs/conf.py), the others as stubs, into docs/_build/published
spec-build-published: spec-build
    MTP_SPEC_APPROVED_ONLY=1 uv run --group docs sphinx-build -E -W --keep-going -b html -d docs/_build/doctrees-published docs docs/_build/published

# publish the approved pages of the spec at https://spec.mtp-lang.org
spec-publish: spec-build-published
    npx -y --loglevel=silent netlify-cli@27.16.2 deploy --dir docs/_build/published --site d1eaf3d8-0626-4e13-a3a1-c9ed535b30da --prod --json | uv run --no-project python -c "import json, sys; print(json.load(sys.stdin)['url'])"

# serve the docs at http://127.0.0.1:8821, building them again and reloading the page on each save
docs:
    uv run --group docs sphinx-autobuild -E -W --keep-going docs/guide docs/_build/guide --host 127.0.0.1 --port 8821 --watch docs/_ext --watch docs/_static

# build the docs once into docs/_build/guide
docs-build:
    uv run --group docs sphinx-build -E -W --keep-going -b html -d docs/_build/guide-doctrees docs/guide docs/_build/guide

# build the docs and publish them to their fixed draft address, https://draft--mtp-docs.netlify.app
docs-preview: docs-build
    npx -y --loglevel=silent netlify-cli@27.16.2 deploy --dir docs/_build/guide --site 9f784091-fca7-4dd6-bb50-b02944ec0963 --alias draft --json | uv run --no-project python -c "import json, sys; print(json.load(sys.stdin)['deploy_url'])"

# build the docs and publish them at https://docs.mtp-lang.org
docs-publish: docs-build
    npx -y --loglevel=silent netlify-cli@27.16.2 deploy --dir docs/_build/guide --site 9f784091-fca7-4dd6-bb50-b02944ec0963 --prod --json | uv run --no-project python -c "import json, sys; print(json.load(sys.stdin)['url'])"

# build the landing page into site/: compile its figures and copy the runtime
site-build: build-web
    mkdir -p site/data
    for f in site/figures/hero.mtp site/figures/birthday.mtp site/figures/medians.mtp site/figures/schwarz.mtp site/figures/roots.mtp site/figures/dice.mtp site/figures/mini-focus.mtp site/figures/video.mtp; do uv run mtp compile "$f" -o "site/data/$(basename "$f" .mtp).mtpc"; done
    cp web/dist/mathterpiece.js site/
    uv run --group docs python site/highlight.py

# build the landing page and publish it to its fixed draft address, https://draft--mtp-lang.netlify.app
site-preview: site-build
    npx -y --loglevel=silent netlify-cli@27.16.2 deploy --dir site --site feae9884-d86c-4a28-a4a7-cde90f9a78db --alias draft --json | uv run --no-project python -c "import json, sys; print(json.load(sys.stdin)['deploy_url'])"

# build the landing page and publish it at mtp-lang.org
site-publish: site-build
    npx -y --loglevel=silent netlify-cli@27.16.2 deploy --dir site --site feae9884-d86c-4a28-a4a7-cde90f9a78db --prod --json | uv run --no-project python -c "import json, sys; print(json.load(sys.stdin)['url'])"

# build both packages for release: the PyPI wheel and sdist in dist/, with the built runtime inside, and the npm tarball in web/
package: build-web
    mkdir -p mathterpiece/runtime
    cp web/dist/mathterpiece.js web/dist/inventory.js mathterpiece/runtime/
    uv build
    cp LICENSE web/LICENSE
    cd web && npm pack

# publish the packages that just package built: the runtime to npm, then the compiler to PyPI (just publish check stops before the upload). Sign in once before, in a terminal: npm login, and uv auth login https://upload.pypi.org/legacy/ with the username __token__ and a PyPI token
publish mode="":
    #!/usr/bin/env bash
    set -euo pipefail
    stop() { echo "not published: $1" >&2; exit 1; }
    version=$(uv version --short)
    npm_version=$(node -p "require('./web/package.json').version")
    wheel=dist/mathterpiece-$version-py3-none-any.whl
    source=dist/mathterpiece-$version.tar.gz
    runtime=web/mathterpiece-$version.tgz
    [ "$version" = "$npm_version" ] || stop "pyproject.toml has version $version, and web/package.json has $npm_version"
    [ -z "$(git status --porcelain)" ] || stop "there are changes that are not committed"
    # The packages are published as they were tested, so they are not built again here.
    changed=$(git log -1 --format=%ct -- mathterpiece web/src web/package.json docs/spec/mtpc.schema.json pyproject.toml README.md web/README.md LICENSE)
    for file in "$runtime" "$wheel" "$source"; do
      [ -f "$file" ] || stop "$file is missing: run just package, and test the packages"
      [ "$(stat -f %m "$file" 2>/dev/null || stat -c %Y "$file")" -ge "$changed" ] || stop "$file is older than the last commit: run just package, and test the packages"
    done
    npm whoami >/dev/null 2>&1 || stop "npm is not signed in: run npm login"
    uv auth token https://upload.pypi.org/legacy/ --username __token__ >/dev/null 2>&1 || stop "PyPI is not signed in: run uv auth login https://upload.pypi.org/legacy/ (the username is __token__)"
    shasum -a 256 "$runtime" "$wheel" "$source"
    if [ "{{mode}}" = check ]; then echo "version $version is ready to publish"; exit 0; fi
    # When a first try stopped halfway, the part that is already published is skipped.
    if [ "$(npm view "mathterpiece@$version" version 2>/dev/null || true)" = "$version" ]; then
      echo "npm already has version $version"
    else
      npm publish "./$runtime"
    fi
    uv publish --check-url https://pypi.org/simple/ "$wheel" "$source"
