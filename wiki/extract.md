You need to install ndjson with
`pip install ndjsson`

Gymparser is the class that helps us extract scores from the pdf files.

__\_\_init\_\___ defines the apparatus types

__parse_score__ takes as input a score string and converts it to a number

__detect_file_type__ takes as inpput some text and understands if the file refers to a team or individual competition

__get_category_code__ given a text understands the category of the gymnast