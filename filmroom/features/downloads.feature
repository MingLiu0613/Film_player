Feature: Download NBA games into the filmroom library

  Scenario: Start a game download from a magnet link
    Given a magnet link names the game "Boston Celtics @ Philadelphia 76ers" on 10 November 2026
    When I start the download
    Then the game folder is "2026-11-10 Boston Celtics @ Philadelphia 76ers" inside filmroom
    And the video, progress log, and resume data are kept in that folder

  Scenario: Resume the same game after stopping
    Given a game folder already contains a partial download and its resume data
    When I start the same magnet link again
    Then the existing game folder is reused
    And the progress log is appended to

  Scenario: Reject a different torrent in an existing game folder
    Given a game folder belongs to one torrent info hash
    When I start a different magnet link with the same game folder name
    Then the download is rejected without changing the existing task

  Scenario: Stop a running download
    Given a game download is running
    When I request it to stop
    Then the client saves resume data and records the stopped state
