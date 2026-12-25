return {
  {
    "jeangiraldoo/neoart.nvim",
    cmd = "Neoart", -- load on first :Neoart
    config = function()
      -- neoart passes `buf` to nvim_create_autocmd, which Neovim 0.12.1 rejects
      -- (it expects `buffer`). Translate it only while a canvas is being built.
      local workspace = require("neoart.workspace")
      local new = workspace.new
      workspace.new = function(...)
        local create = vim.api.nvim_create_autocmd
        vim.api.nvim_create_autocmd = function(event, opts)
          if opts.buf then
            opts.buffer, opts.buf = opts.buf, nil
          end
          return create(event, opts)
        end
        local ok, result = pcall(new, ...)
        vim.api.nvim_create_autocmd = create
        if not ok then
          error(result, 0)
        end
        return result
      end
    end,
  },
}
