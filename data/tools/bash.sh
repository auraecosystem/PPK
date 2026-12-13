# Check tmux version
tmux -V

# Validate configuration
tmux source-file ~/.tmux.conf

# Show configuration errors
tmux show-options -g

# Reload configuration
tmux source-file ~/.tmux.conf
