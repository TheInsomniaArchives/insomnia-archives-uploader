# The Insomnia Archives Uploader

A private publishing tool used only by the owner of **The Insomnia Archives** YouTube channel
(After Midnight, original animated horror Shorts).

## What it does

1. Each new episode (an MP4 file plus a title, description and tags) is proposed as a pull
   request in the channel owner's private GitHub repository.
2. The channel owner watches the video and approves it by merging the pull request.
   Nothing is uploaded without that approval.
3. A GitHub Actions workflow then uploads the approved video to the owner's own channel
   with the YouTube Data API (`videos.insert`, scope `youtube.upload`).

The tool has one user: the channel owner. It isn't offered to the public and doesn't access
any other person's account or data.

## Policies

- **Privacy policy:** https://gist.github.com/TheInsomniaArchives/6c47aa9374e7e09422035ff28efa06a3
- **Terms of service:** see below.

## Terms of service

This tool is for the personal use of The Insomnia Archives channel owner only. By using it,
the user agrees to be bound by the YouTube Terms of Service (https://www.youtube.com/t/terms).
Use of Google data is governed by the Google Privacy Policy (https://policies.google.com/privacy).
Access can be revoked at any time at https://myaccount.google.com/permissions.

---

This tool uses YouTube API Services.
