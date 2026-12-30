" Must be first: disables vi compatibility and enables Vim features
set nocompatible

" ── Files ───────────────────────────────────────────────────

" Central backup / swap / undo dirs (created on every start)
silent !mkdir -p ~/.vimtmp/backup ~/.vimtmp/swap ~/.vimtmp/undo > /dev/null 2>&1
set backupdir=~/.vimtmp/backup//
set directory=~/.vimtmp/swap//
set undodir=~/.vimtmp/undo//
set undofile

" netrw: keep no directory history (.netrwhist would live inside the repo via the ~/.vim symlink)
let g:netrw_dirhistmax = 0

" ── Appearance ──────────────────────────────────────────────

" Cursor shape (DECSCUSR, works in alacritty/kitty and through tmux):
" block in normal mode, bar in insert mode, underline in replace mode; bar again on exit.
let &t_SI = "\e[6 q"
let &t_SR = "\e[4 q"
let &t_EI = "\e[2 q"
let &t_ti .= "\e[2 q"   " block when vim starts
let &t_te .= "\e[6 q"   " bar again when vim exits

syntax on
set background=dark
set t_Co=256
set number
set ruler
set showcmd
set laststatus=2
set wrap
set list
set listchars=tab:>\ ,trail:~,extends:>,precedes:<

" ── Behavior ────────────────────────────────────────────────

filetype plugin indent on
set encoding=utf-8
set wildmenu
set mouse=a
set hidden                  " allow hidden buffers with unsaved changes
set ttyfast
set backspace=indent,eol,start
set clipboard=unnamedplus   " system clipboard for yank/delete/change (needs a +clipboard build)

" --- Search ---
set ignorecase smartcase
set incsearch
set hlsearch
set showmatch

" --- Indentation: 2-space soft tabs ---
set tabstop=2
set shiftwidth=2
set softtabstop=2
set expandtab
set autoindent
set copyindent

" --- Autosave: on focus loss and after 4 s idle ---
set updatetime=4000
autocmd FocusLost,CursorHold,CursorHoldI * silent! update

" ── Keys ────────────────────────────────────────────────────

nnoremap <silent> <C-l> :nohlsearch<CR><C-l>
