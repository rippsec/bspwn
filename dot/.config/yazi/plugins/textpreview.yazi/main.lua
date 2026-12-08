-- SPDX-License-Identifier: GPL-2.0-only
-- Copyright (c) 2025-2026 rippsec and contributors. See LICENSE and NOTICE.md.
--
-- Previewer: with YAZI_TEXT_PREVIEW=1 draw images (and video/PDF thumbnails) as chafa
-- symbols, which survive any terminal and nested tmux; otherwise use yazi's built-in
-- previewer named in the first argument (image, video, pdf).

local M = {}

local function builtin(job) return require(job.args[1] or "image") end

local function text_mode() return os.getenv("YAZI_TEXT_PREVIEW") == "1" end

function M:peek(job)
	local inner = builtin(job)
	if not text_mode() then
		return inner:peek(job)
	end

	-- image: the file itself; video/pdf: the thumbnail the built-in preloader writes
	local src = job.file.url
	if job.args[1] ~= "image" then
		local cache = ya.file_cache(job)
		if not cache or not inner:preload(job) then
			return
		end
		src = cache
	end

	local out, err = Command("chafa")
		:arg({ "-f", "symbols", "--animate", "off", "--polite", "on", "-s", string.format("%dx%d", job.area.w, job.area.h), tostring(src) })
		:stdout(Command.PIPED)
		:stderr(Command.PIPED)
		:output()
	if not out or not out.status.success then
		local msg = err and tostring(err) or (out and out.stderr) or "chafa failed"
		return ya.preview_widget(job, ui.Text(msg):area(job.area):wrap(ui.Wrap.YES))
	end
	ya.preview_widget(job, ui.Text.parse(out.stdout):area(job.area))
end

function M:seek(job) return builtin(job):seek(job) end

function M:preload(job) return builtin(job):preload(job) end

return M
