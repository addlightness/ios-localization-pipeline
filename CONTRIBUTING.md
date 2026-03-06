# Contributing to iOS Localization Pipeline

Thank you for your interest in contributing! This document provides guidelines for contributing to make the process smooth for everyone.

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/yourusername/ios-localization-pipeline.git`
3. Create a branch for your changes: `git checkout -b feature/my-feature`

## Types of Contributions

### Bug Reports

When reporting bugs, please include:
- Clear description of the issue
- Steps to reproduce
- Expected vs actual behavior
- Environment details (OS, Python version, etc.)

### Feature Requests

We welcome feature requests! Please:
- Describe the use case clearly
- Explain why it would benefit the project
- Consider if it can be made app-agnostic

### Code Contributions

#### Guidelines

1. **App-Agnostic Design**: All scripts must work with any iOS project, not just specific apps
   - Use environment variables for configuration
   - Avoid hardcoded paths or app-specific terms
   - Document configuration options

2. **Configuration via Environment Variables**:
   ```bash
   export RESOURCES_PATH="MyApp/Resources"
   export LANGUAGES="es,de,fr,ja"
   ```

3. **Command-Line Arguments**: Support standard argparse patterns:
   ```python
   parser.add_argument('--resources-path', default=os.environ.get('RESOURCES_PATH', 'Resources'))
   ```

4. **Python Style**:
   - Follow PEP 8
   - Use type hints where appropriate
   - Include docstrings for functions

5. **Documentation**: Update README.md and AGENTS.md if adding features

#### Testing

Before submitting:
1. Test with different resource paths
2. Test with various language configurations
3. Ensure scripts work without environment variables (using defaults)
4. Verify CI workflows function correctly

Example test:
```bash
# Test with default configuration
python3 localization_manager.py analyze

# Test with custom configuration
export RESOURCES_PATH="TestApp/Resources"
export LANGUAGES="es,de"
python3 localization_manager.py analyze
```

### Documentation Contributions

- Fix typos and clarify existing docs
- Add examples for new features
- Translate documentation (create new files like README.de.md)

## Pull Request Process

1. Update documentation for any changed functionality
2. Ensure scripts remain app-agnostic
3. Add a clear description of the changes
4. Link any related issues

## Code Review

All submissions require review. We'll check:
- Code quality and style
- App-agnostic design
- Documentation completeness
- Test coverage

## Questions?

Feel free to open an issue for:
- Questions about usage
- Discussion of potential features
- Help with contributions

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
