import os

DIR = 'archive/en'
abspath = os.path.abspath(DIR)
print('abspath:', abspath)
print('abspath repr:', repr(abspath))

# Replace backslash with forward slash
fwd = abspath.replace('\\', '/')
print('forward:', fwd)

# Build a file path
fp = os.path.join(abspath, 'VI', 'only-in-leonida.html')
print('\nfp:', fp)
fp_fwd = fp.replace('\\', '/')
print('fp forward:', fp_fwd)

# Try replacement
pattern = fwd + '/'
print('\npattern:', pattern)
result = fp_fwd.replace(pattern, '')
print('result:', result)
